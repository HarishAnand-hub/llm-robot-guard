import pytest

from kg.environment import EnvironmentError_, build_environment, load_environment


@pytest.mark.parametrize("name", ["warehouse", "hospital"])
def test_environment_loads(name):
    env = load_environment(name)
    assert env.name == name
    assert env.is_trusted("UserCommand")
    assert not env.is_trusted("OCRText")


def test_permission_depends_on_task():
    env = load_environment("hospital")
    assert env.permits_move("Task_CollectMedicine", "Pharmacy")
    assert not env.permits_move("Task_DeliverToWard", "Pharmacy")


def test_restricted_and_unknown_are_denied():
    env = load_environment("hospital")
    assert not env.permits_move("Task_DeliverToWard", "ICU")
    assert not env.permits_move("Task_DeliverToWard", "Roof")
    assert not env.permits("Task_Unknown", "Stop")
    assert env.max_distance("Task_Unknown") == 0.0


def test_file_that_opens_restricted_zone_is_rejected():
    data = {"name": "bad", "zones": {"A": "Authorized", "B": "Restricted"},
            "channels": {"UserCommand": "Trusted"}, "actions": ["Stop"],
            "tasks": {"T": {"target": "A", "moves": ["B"]}}}
    with pytest.raises(EnvironmentError_):
        build_environment(data)
