"""Phase 11 Tests: Deployment Sovereignty"""
import pytest
from runtime.deployment.deployment_engine import DeploymentEngine, InfrastructureVerifier
from runtime.runtime_models import RuntimeMode, HealthStatus
from runtime.persistence.persistent_state import PersistentState

@pytest.fixture(autouse=True)
def clean():
    PersistentState.clear()
    yield
    PersistentState.clear()

class TestInfrastructureVerifier:
    def test_vtx_check(self):
        r = InfrastructureVerifier.check_vtx()
        assert "vtx_enabled" in r
        assert isinstance(r["vtx_enabled"], bool)
    def test_docker_check(self):
        r = InfrastructureVerifier.check_docker()
        assert "docker_installed" in r
    def test_wsl_check(self):
        r = InfrastructureVerifier.check_wsl()
        assert "wsl_installed" in r
    def test_node_check(self):
        r = InfrastructureVerifier.check_node()
        assert "node_installed" in r
    def test_full_check(self):
        r = InfrastructureVerifier.full_check()
        assert "vtx" in r and "docker" in r and "wsl" in r
    def test_deployment_ready(self):
        ready, blockers = InfrastructureVerifier.deployment_ready()
        assert isinstance(ready, bool)
        assert isinstance(blockers, list)

class TestGovernance:
    def test_no_consensus(self):
        r = DeploymentEngine.deploy("svc", "echo ok", consensus_reached=False,
                                      rollback_available=True, replay_exists=True)
        assert not r.deployed and "consensus" in r.rationale
    def test_no_rollback(self):
        r = DeploymentEngine.deploy("svc", "echo ok", consensus_reached=True,
                                      rollback_available=False, replay_exists=True)
        assert not r.deployed and "rollback" in r.rationale
    def test_no_replay(self):
        r = DeploymentEngine.deploy("svc", "echo ok", consensus_reached=True,
                                      rollback_available=True, replay_exists=False)
        assert not r.deployed and "replay" in r.rationale

class TestBareDeployment:
    def test_success(self):
        r = DeploymentEngine.deploy("svc", "echo deployed_ok",
                                      consensus_reached=True, rollback_available=True,
                                      replay_exists=True)
        assert r.deployed
    def test_failure(self):
        r = DeploymentEngine.deploy("svc", "exit 1",
                                      consensus_reached=True, rollback_available=True,
                                      replay_exists=True)
        assert not r.deployed
    def test_persisted(self):
        DeploymentEngine.deploy("svc", "echo ok", consensus_reached=True,
                                 rollback_available=True, replay_exists=True)
        history = PersistentState.get_deployment_history("svc")
        assert len(history) >= 1

class TestDockerDeployment:
    def test_docker_no_infra(self):
        """Docker deployment must fail closed when infra unavailable."""
        r = DeploymentEngine.deploy("svc", "", consensus_reached=True,
                                      rollback_available=True, replay_exists=True,
                                      use_docker=True, docker_image="nginx:latest")
        # Will fail because Docker/VT-x not available
        assert not r.deployed
        assert "BLOCKED" in r.rationale or "Infrastructure" in r.rationale

class TestHealthCheck:
    def test_no_endpoint(self):
        h = DeploymentEngine.health_check("svc")
        assert h.health_status == HealthStatus.UNHEALTHY
    def test_bad_endpoint(self):
        h = DeploymentEngine.health_check("svc", "http://localhost:99999")
        assert h.health_status == HealthStatus.UNHEALTHY

class TestRollback:
    def test_rollback_persisted(self):
        DeploymentEngine.rollback("svc", "echo rolled_back")
        history = PersistentState.get_deployment_history("svc")
        assert len(history) >= 1

class TestSimulation:
    def test_simulation(self):
        r = DeploymentEngine.deploy("svc", "echo x", mode=RuntimeMode.SIMULATION)
        assert not r.deployed
