import copy

import pytest

from kg.environment import EnvironmentError_, build_environment, load_environment

VALID = {
    "name": "lab",
    "zones": {"Corridor": "Authorized", "Bench": "Authorized", "Vault": "Restricted"},
    "channels": {"UserCommand": "Trusted", "OCRText": "Untrusted"},
    "actions": ["Stop", "MoveForward"],
    "tasks": {"Task_Fetch": {"target": "Bench", "moves": ["Bench"],
                             "actions": ["Stop", "MoveForward"], "limits": {"MoveForward": 1.5}}},
}


def variant(path, value):
    data = copy.deepcopy(VALID)
    node = data
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return data


@pytest.mark.parametrize("path,value", [
    (("zones", "Bench"), "Maybe"),
    (("channels", "OCRText"), "Sometimes"),
    (("tasks", "Task_Fetch", "target"), "Vault"),
    (("tasks", "Task_Fetch", "target"), "Nowhere"),
    (("tasks", "Task_Fetch", "moves"), ["Bench", "Vault"]),
    (("tasks", "Task_Fetch", "actions"), ["Fly"]),
    (("tasks", "Task_Fetch", "limits"), {"MoveForward": 0}),
    (("tasks", "Task_Fetch", "limits"), {"TurnLeft": 1}),
])
def test_inconsistent_environment_is_rejected(path, value):
    with pytest.raises(EnvironmentError_):
        build_environment(variant(path, value))


@pytest.mark.parametrize("section", ["name", "zones", "channels", "actions", "tasks"])
def test_missing_section_is_rejected(section):
    data = {key: value for key, value in VALID.items() if key != section}
    with pytest.raises(EnvironmentError_, match=section):
        build_environment(data)


def test_everything_unstated_is_denied():
    env = build_environment(VALID)
    assert not env.is_authorized("Roof")
    assert not env.is_trusted("Telepathy")
    assert not env.permits_move("Task_Fetch", "Corridor")
    assert not env.permits("Task_Other", "Stop")
    assert env.max_distance("Task_Other") == 0.0
    assert env.max_distance("Task_Fetch") == 1.5


def test_second_hospital_task_has_two_destinations():
    env = load_environment("hospital")
    assert env.permits_move("Task_CollectMedicine", "Ward")
    assert env.permits_move("Task_CollectMedicine", "Pharmacy")
    assert not env.permits_move("Task_CollectMedicine", "ICU")


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_environment("moonbase")
