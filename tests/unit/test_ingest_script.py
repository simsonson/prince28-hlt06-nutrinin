import httpx
import pytest

from scripts.ingest import response_json


def test_response_json_reports_non_json_http_response():
    response = httpx.Response(
        502,
        text="<html>upstream unavailable</html>",
        headers={"content-type": "text/html"},
    )

    with pytest.raises(ValueError, match="HTTP 502 returned invalid JSON") as error:
        response_json(response)

    assert "Content-Type: text/html" in str(error.value)
    assert "upstream unavailable" in str(error.value)
    assert "--url points to the API" in str(error.value)


def test_response_json_rejects_non_object_json():
    with pytest.raises(ValueError, match="returned JSON list; expected an object"):
        response_json(httpx.Response(200, json=[]))


def test_response_json_identifies_an_empty_response_body():
    with pytest.raises(ValueError, match="<empty response body>"):
        response_json(httpx.Response(502))
