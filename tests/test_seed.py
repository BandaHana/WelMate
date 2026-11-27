import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
from uuid import uuid4
from sqlalchemy.exc import IntegrityError
from tests.test_api import app, TestClient
from backend.seed_knowledge import ensure_seeded, KB_PATH


class SeedTests(unittest.TestCase):
    def test_knowledge_reload_preserves_progress_and_bad_import_rolls_back(self):
        records=[json.loads(line) for line in KB_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
        card=next(r['id'] for r in records if r['type']=='knowledge_card')
        headers={'X-Learner-Id':str(uuid4())}
        with TestClient(app) as client, tempfile.TemporaryDirectory() as temp:
            client.put(f'/api/v1/learning/progress/{card}',headers=headers)
            original=client.get('/health').json()['knowledge_counts']
            records[0]['title']+=' 测试重载'
            file=Path(temp)/'kb.jsonl'
            file.write_text('\n'.join(json.dumps(r,ensure_ascii=False) for r in records), encoding="utf-8")
            with patch('backend.seed_knowledge.KB_PATH',file):
                self.assertEqual(ensure_seeded(),len(records))
                self.assertEqual(ensure_seeded(),0)
                self.assertEqual(client.get('/api/v1/learning/progress',headers=headers).json()['total'],1)
                file.write_text(file.read_text(encoding="utf-8")+'\n'+json.dumps(records[0],ensure_ascii=False), encoding="utf-8")
                with self.assertRaises(IntegrityError):
                    ensure_seeded()
                self.assertEqual(client.get('/health').json()['knowledge_counts'],original)
            ensure_seeded()
