import adviser, pytest
from pydantic import ValidationError


def test_controlled_advice():
    assert adviser.Advice(choices=["review"]).choices == ["review"]
    for invalid in [
        {"choices": ["verified"]},
        {"choices": ["context"], "state": "Verified"},
    ]:
        with pytest.raises(ValidationError):
            adviser.Advice(**invalid)
