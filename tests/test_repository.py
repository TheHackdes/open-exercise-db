"""The real dataset of this repository must always validate without errors."""

from edb import ROOT
from edb.validate import validate


def test_repository_dataset_has_no_errors():
    ds = validate(ROOT)
    errors = [str(i) for i in ds.issues if i.level == "error"]
    assert errors == []
