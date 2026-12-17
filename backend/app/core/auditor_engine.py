"""Motore di asseverazione crittografica per l'Auditor Portal.

Due percorsi, entrambi con lettura REALE del registro append-only:
- ``verify_root``: l'auditor presenta una Merkle Root (es. dal QR del documento) e la si confronta;
- ``verify_from_data``: l'auditor fornisce i dati di costo originali; la radice viene ricalcolata in locale con
  lo stesso motore deterministico e poi confrontata.

Un budget è "valido e inalterato" solo se: il progetto è registrato, la radice coincide, la firma della voce è
valida e l'INTERA catena del registro è integra. Un progetto non registrato non è mai valido.
"""
from __future__ import annotations

import json
import time
from datetime import date
from typing import Any, Dict, List, Optional

from app.core.db import connect
from app.core.deterministic_engine import DeterministicEngine, engine_version
from app.core.merkle_tree import MerkleTreeEngine, normalize_root
from app.core.registry import Attestation, Registry, attestation_dict, verify_attestation
from app.models.schemas import AuditVerificationResponse, CostCategory, CostItemInput, GrantRuleSet


SEVERAL = "Questo codice di progetto è stato usato da più studi e nessuna delle loro registrazioni ha questa impronta: controlla il codice e l'impronta scritti sul documento."
ENGINE_CHANGED = ("Dopo la registrazione il motore di calcolo di QUANTO è stato aggiornato: rifare i conti può dare un'impronta diversa anche con gli stessi dati. "
                  "Non vuol dire che il budget sia stato cambiato: verifica l'impronta scritta sul documento con «Verifica impronta».")


class AuditorVerificationEngine:
    def _compare(self, project_id: str, provided_root: str, recomputed: bool, started: float, scope: Optional[str] = None) -> AuditVerificationResponse:
        provided = normalize_root(provided_root)
        att, found = Registry.find(project_id, provided, scope)
        chain = Registry.verify_chain()
        signature_ok = bool(att and verify_attestation(attestation_dict(att)))
        same = bool(att and att.merkle_root == provided)
        note = None
        if att is None and found:
            note = SEVERAL
        elif att and not same and recomputed and self._calculation(att).get("engine_version") != engine_version():
            note = ENGINE_CHANGED
        return AuditVerificationResponse(
            project_id=project_id,
            provided_merkle_root="0x" + provided,
            registered_merkle_root=("0x" + att.merkle_root) if att else "",
            registration_found=found > 0,
            is_valid_and_unaltered=bool(same and signature_ok and chain.intact),
            signature_valid=signature_ok,
            chain_intact=chain.intact,
            chain_entries=chain.entries,
            registered_at=att.registered_at if att else None,
            seq=att.seq if att else None,
            entry_hash=att.entry_hash if att else None,
            key_id=att.key_id if att else None,
            recomputed_from_data=recomputed,
            note=note,
            verification_time_seconds=round(time.perf_counter() - started, 3),
        )

    @staticmethod
    def _calculation(att: Attestation) -> Dict[str, Any]:
        """Il calcolo che ha prodotto l'impronta registrata, dalla memoria delle esecuzioni: con quale data di Fonte B e con quale versione del motore."""
        with connect() as conn:
            row = conn.execute("SELECT response_json FROM runs WHERE kind='VALIDATE' AND merkle_root IN (?,?) ORDER BY id DESC LIMIT 1",
                               (att.merkle_root, "0x" + att.merkle_root)).fetchone()
        return json.loads(row["response_json"]) if row and row["response_json"] else {}

    def verify_root(self, project_id: str, merkle_root: str, scope: Optional[str] = None) -> AuditVerificationResponse:
        return self._compare(project_id, merkle_root, recomputed=False, started=time.perf_counter(), scope=scope)

    def verify_from_data(self, project_id: str, cost_items: List[CostItemInput], grant_rules: GrantRuleSet,
                         entity_liquidity_eur: Optional[float] = None,
                         baseline_totals: Optional[Dict[CostCategory, float]] = None, reference_date=None, scope: Optional[str] = None) -> AuditVerificationResponse:
        """Rifà i conti con la data di Fonte B usata alla registrazione. Se più studi hanno lo stesso codice si prova con la data di ognuno, finché un'impronta torna."""
        started = time.perf_counter()
        registered = Registry.candidates(project_id, scope)[:5]
        dates: List[Optional[date]] = [reference_date] if reference_date else []
        if not dates:
            for a in registered:
                ref = self._calculation(a).get("reference_date")
                day = date.fromisoformat(ref) if ref else None
                if day not in dates:
                    dates.append(day)
        first: Optional[str] = None
        for day in dates or [None]:
            validated = DeterministicEngine.validate_budget(cost_items, grant_rules, entity_liquidity_eur=entity_liquidity_eur,
                                                            baseline_totals=baseline_totals, reference_date=day)
            root = MerkleTreeEngine.compute_merkle_root([v.item_hash_sha256 for v in validated])
            first = first or root
            if any(a.merkle_root == root for a in registered):
                first = root
                break
        return self._compare(project_id, first or "", recomputed=True, started=started, scope=scope)
