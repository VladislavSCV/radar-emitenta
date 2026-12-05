#!/usr/bin/env python3
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from radar.sources.cbonds import CbondsClient

c = CbondsClient({})
# ask for useful fields + sorting if API supports
body = {
    "quantity": {"limit": 5, "offset": 0},
    "sorting": [{"field": "announcement_date", "order": "desc"}],
    "fields": [
        {"field": "id"},
        {"field": "emission_id"},
        {"field": "emission_isin_code"},
        {"field": "announcement_date"},
        {"field": "default_date"},
        {"field": "estimated_date"},
        {"field": "actual_date"},
        {"field": "status_id"},
        {"field": "type_id"},
        {"field": "is_bond_first_default"},
        {"field": "is_issuer_first_default"},
        {"field": "emission_emitent_name_rus"},
        {"field": "emitent_name_rus"},
        {"field": "emission_document_rus"},
        {"field": "comment_rus"},
        {"field": "type_name_rus"},
        {"field": "status_name_rus"},
    ],
}
try:
    data = c._post("get_emission_default", body)
except Exception as e:
    print("ERR", e)
    data = c._post("get_emission_default", {"quantity": {"limit": 5, "offset": 0}})
print(json.dumps(data, ensure_ascii=False, indent=2)[:4000])
