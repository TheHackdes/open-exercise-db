"""The scaffolding command and the copy-paste templates must produce valid files."""

from edb import ROOT, yamlio
from edb.dataset import _schema_errors
from edb.new import main
from edb.validate import validate

from conftest import write_repo

ARGS = [
    "close-grip-push-up", "--category", "calisthenics",
    "--equipment", "bodyweight:primary", "--pattern", "horizontal_push", "--mechanics", "compound",
    "--laterality", "bilateral", "--resistance", "bodyweight", "--tracking", "reps",
    "--primary", "triceps_brachii", "--secondary", "pectoralis_major_sternocostal",
    "--stabilizers", "abdominals", "--name-en", "Close-grip push-up", "--name-fr", "Pompe serrée",
]


def errors(root):
    return [str(i) for i in validate(root).issues if i.level == "error"]


def test_new_exercise_needs_texts_then_validates(tmp_path):
    write_repo(tmp_path)
    assert main([*ARGS, "--root", str(tmp_path)]) == 0
    data = yamlio.read(tmp_path / "data/exercises/close-grip-push-up.yaml")
    assert data["equipment"] == [{"id": "bodyweight", "role": "primary"}]
    assert data["created"] == data["modified"]
    # placeholders are refused until replaced
    assert any("placeholder" in e for e in errors(tmp_path))
    for lang in ("en", "fr"):
        path = tmp_path / f"i18n/{lang}/exercises/close-grip-push-up.yaml"
        path.write_text(path.read_text().replace("TODO", "Done").replace("À COMPLÉTER", "Fait"))
    assert errors(tmp_path) == []


def test_new_refuses_existing_and_bad_ids(tmp_path):
    write_repo(tmp_path)
    assert main(["push-up", "--root", str(tmp_path)]) == 2
    assert main(["Bad Id", "--root", str(tmp_path)]) == 2


def test_templates_match_the_schemas():
    exercise = yamlio.read(ROOT / "docs/templates/exercise.template.yaml")
    text = yamlio.read(ROOT / "docs/templates/exercise-text.template.yaml")
    assert _schema_errors(exercise, "exercise") == []
    assert _schema_errors(text, "translation") == []
