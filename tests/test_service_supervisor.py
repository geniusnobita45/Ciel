"""Phase 10 Tests: Service Supervisor — REMEDIATED. Real psutil."""
import os, pytest
from runtime.supervisor.service_supervisor import ServiceSupervisor
from runtime.runtime_models import HealthStatus

@pytest.fixture(autouse=True)
def clean():
    ServiceSupervisor.clear()
    yield

class TestRegister:
    def test_register_no_pid(self):
        h = ServiceSupervisor.register("api_server")
        assert h.status == HealthStatus.HEALTHY
    def test_register_real_pid(self):
        h = ServiceSupervisor.register("self", pid=os.getpid())
        assert h.status == HealthStatus.HEALTHY
    def test_register_dead_pid(self):
        h = ServiceSupervisor.register("dead", pid=99999)
        assert h.status == HealthStatus.CRASHED  # REAL: PID doesn't exist

class TestHealthCheck:
    def test_healthy(self):
        ServiceSupervisor.register("svc")
        h = ServiceSupervisor.check_health("svc", error_rate=0.01, memory_mb=100, cpu_percent=20)
        assert h.status == HealthStatus.HEALTHY
    def test_degraded(self):
        ServiceSupervisor.register("svc")
        h = ServiceSupervisor.check_health("svc", error_rate=0.15, memory_mb=900, cpu_percent=50)
        assert h.status == HealthStatus.DEGRADED
    def test_unhealthy(self):
        ServiceSupervisor.register("svc")
        h = ServiceSupervisor.check_health("svc", error_rate=0.5, memory_mb=2000, cpu_percent=95)
        assert h.status == HealthStatus.UNHEALTHY
    def test_crash_predicted(self):
        ServiceSupervisor.register("svc")
        h = ServiceSupervisor.check_health("svc", error_rate=0.5, memory_mb=2000, cpu_percent=95)
        assert h.crash_predicted
    def test_dead_pid_detected(self):
        ServiceSupervisor.register("dead", pid=99999)
        h = ServiceSupervisor.check_health("dead")
        assert h.status == HealthStatus.CRASHED
    def test_real_pid_healthy(self):
        ServiceSupervisor.register("self", pid=os.getpid())
        h = ServiceSupervisor.check_health("self")
        assert h.status == HealthStatus.HEALTHY
    def test_unregistered(self):
        h = ServiceSupervisor.check_health("nonexistent")
        assert h.status == HealthStatus.CRASHED

class TestObservability:
    def test_all_visible(self):
        ServiceSupervisor.register("a")
        ServiceSupervisor.register("b")
        services = ServiceSupervisor.list_services()
        assert "a" in services and "b" in services

class TestProperties:
    def test_frozen(self):
        h = ServiceSupervisor.register("svc")
        with pytest.raises(AttributeError):
            h.status = HealthStatus.CRASHED
    def test_has_rationale(self):
        ServiceSupervisor.register("svc")
        h = ServiceSupervisor.check_health("svc")
        assert "REAL" in h.rationale
