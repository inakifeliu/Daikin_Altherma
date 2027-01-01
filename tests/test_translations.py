"""Every language has the same texts, and the names fit on the cards."""

import json
from pathlib import Path
import re

import pytest

from custom_components.daikin_altherma_lan import binary_sensor, sensor, switch

FILES = Path(__file__).parent.parent / "custom_components/daikin_altherma_lan/translations"
LANGUAGES = {"ca", "de", "en", "es", "fr"}
MAX_NAME = 22


def load(language):
    return json.loads((FILES / f"{language}.json").read_text(encoding="utf-8"))


def flatten(node, prefix=""):
    if isinstance(node, str):
        return {prefix: node}
    return {k: v for key, sub in node.items() for k, v in flatten(sub, f"{prefix}.{key}").items()}


def test_languages():
    assert {f.stem for f in FILES.glob("*.json")} == LANGUAGES


@pytest.mark.parametrize("language", sorted(LANGUAGES))
def test_texts(language):
    english, other = flatten(load("en")), flatten(load(language))
    assert other.keys() == english.keys()
    for key, text in english.items():
        assert sorted(re.findall(r"{\w+}", other[key])) == sorted(re.findall(r"{\w+}", text)), key
    names = [e["name"] for platform in load(language)["entity"].values() for e in platform.values()]
    assert [n for n in names if len(n) > MAX_NAME] == []


def test_every_entity_has_a_name():
    entity = load("en")["entity"]
    for platform, descriptions in (
        ("sensor", sensor.SENSORS), ("binary_sensor", binary_sensor.BINARY_SENSORS), ("switch", switch.SWITCHES),
    ):
        assert {d.translation_key for d in descriptions} == set(entity[platform])
