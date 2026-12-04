import os
import subprocess
import sys
from semantic.service.vocabulary import ROOT, S, resource
from semantic.service.graph_store import GraphStore
from semantic.service.repository import Repository, get_value
from .conftest import password_hash, TEST_PASSWORD


def test_clean_clone_initialization_and_secure_bootstrap(tmp_path):
    target = tmp_path / "clean-clone.ttl"
    env = {**os.environ, "KNOWLEDGE_FILE": str(target), "BOOTSTRAP_ADMIN_USERNAME": "primeradmin", "BOOTSTRAP_ADMIN_PASSWORD": TEST_PASSWORD}
    command = [sys.executable, str(ROOT / 'scripts' / 'init_data.py')]
    demo = subprocess.run(command + ['--demo'], cwd=ROOT, env=env, capture_output=True)
    assert demo.returncode == 0
    before = target.read_bytes()
    assert subprocess.run(command + ['--demo'], cwd=ROOT, env=env, capture_output=True).returncode != 0
    assert target.read_bytes() == before
    assert subprocess.run(command + ['--admin'], cwd=ROOT, env=env, capture_output=True).returncode == 0
    store = GraphStore(target)
    try:
        repo = Repository(store)
        credential = repo.credentials(username='primeradmin')
        assert credential['rol'] == 'admin'
        assert credential['password'] != TEST_PASSWORD
        salt, hash_value = credential['password'].split(':')
        import hashlib
        assert hashlib.scrypt(TEST_PASSWORD.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64).hex() == hash_value
    finally:
        store.close()
    before = target.read_bytes()
    assert subprocess.run(command + ['--admin'], cwd=ROOT, env=env, capture_output=True).returncode != 0
    assert target.read_bytes() == before
