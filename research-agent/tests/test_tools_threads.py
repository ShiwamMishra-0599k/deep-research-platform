"""The four sync libraries (DDG, PyMuPDF, Wikipedia, yfinance) must run off the event loop thread."""
import sys
import threading
import types

import pytest

from research_agent.agent import tools


@pytest.fixture(autouse=True)
def no_cache(monkeypatch):
    async def miss(*a, **k):
        return None

    monkeypatch.setattr(tools, "cache_get", miss)
    monkeypatch.setattr(tools, "cache_set", miss)


def _recorder():
    seen = []
    return seen, lambda: seen.append(threading.get_ident())


def _fake_module(monkeypatch, name, **attrs):
    monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(**attrs))


async def test_ddg_runs_in_thread(monkeypatch):
    seen, mark = _recorder()

    class DDGS:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, q, max_results):
            mark()
            return [{"title": "T", "body": "B", "href": "https://x.test"}]

    monkeypatch.setattr(tools.settings, "EXA_API_KEY", "")
    monkeypatch.setattr(tools.settings, "TAVILY_API_KEY", "")
    _fake_module(monkeypatch, "duckduckgo_search", DDGS=DDGS)
    out = await tools.web_search.coroutine("q")
    assert "https://x.test" in out
    assert seen and seen[0] != threading.get_ident()


async def test_pdf_parse_runs_in_thread(monkeypatch):
    seen, mark = _recorder()

    class Doc:
        def __enter__(self):
            mark()
            return self

        def __exit__(self, *a):
            return False

        def __iter__(self):
            return iter([types.SimpleNamespace(get_text=lambda: "pdf text")])

    async def public(url):
        return "93.184.215.14"

    async def body(url):
        return b"%PDF-"

    class NoJina:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            raise RuntimeError("jina down")

        async def __aexit__(self, *a):
            return False

    monkeypatch.setattr(tools, "resolve_public", public)
    monkeypatch.setattr(tools, "safe_get", body)
    monkeypatch.setattr(tools.httpx, "AsyncClient", NoJina)
    _fake_module(monkeypatch, "fitz", open=lambda **k: Doc())
    assert await tools.read_webpage.coroutine("https://example.test/a.pdf") == "pdf text"
    assert seen and seen[0] != threading.get_ident()


async def test_wikipedia_runs_in_thread(monkeypatch):
    seen, mark = _recorder()

    class Wiki:
        def __init__(self, **k):
            pass

        def page(self, q):
            mark()
            return types.SimpleNamespace(exists=lambda: True, summary="wiki summary")

    _fake_module(monkeypatch, "wikipediaapi", Wikipedia=Wiki)
    assert await tools.wiki_search.coroutine("q") == "wiki summary"
    assert seen and seen[0] != threading.get_ident()



async def test_wikipedia_falls_back_to_search(monkeypatch):
    """No exact title: use Wikipedia's own search (the old `wikipedia` package was never installed)."""
    class Wiki:
        def __init__(self, **k):
            pass

        def page(self, q):
            return types.SimpleNamespace(exists=lambda: q == "Canberra", summary="Canberra summary")

    def fake_get(url, params, **k):
        assert url.startswith("https://en.wikipedia.org/") and params["search"] == "why canberra"
        return types.SimpleNamespace(raise_for_status=lambda: None, json=lambda: ["why canberra", ["Canberra"]])

    _fake_module(monkeypatch, "wikipediaapi", Wikipedia=Wiki)
    monkeypatch.setattr(tools.httpx, "get", fake_get)
    assert await tools.wiki_search.coroutine("why canberra") == "Canberra summary"

async def test_yfinance_runs_in_thread(monkeypatch):
    seen, mark = _recorder()

    class Ticker:
        def __init__(self, sym):
            self.sym = sym

        @property
        def info(self):
            mark()
            return {"regularMarketPrice": 100.0, "currency": "USD", "shortName": "Acme"}

    _fake_module(monkeypatch, "yfinance", Ticker=Ticker)
    monkeypatch.setattr(tools, "_build_stock_result", lambda sym, info: ("S", "R") if info else None)
    assert await tools.get_stock_price.coroutine("ACME") == "S\nR"
    assert seen and seen[0] != threading.get_ident()


async def test_nearby_places_tries_next_overpass_mirror(monkeypatch):
    posted = []

    class Resp:
        def __init__(self, data, ok=True):
            self._d, self._ok = data, ok

        def raise_for_status(self):
            if not self._ok:
                raise RuntimeError("502")

        def json(self):
            return self._d

    class Client:
        def __init__(self, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, **k):
            return Resp([{"lat": "28.6", "lon": "77.2", "display_name": "CP"}])

        async def post(self, url, **k):
            posted.append(url)
            if len(posted) == 1:
                return Resp({}, ok=False)
            return Resp({"elements": [{"lat": 28.6, "lon": 77.2, "tags": {"name": "City Hospital"}}]})

    monkeypatch.setattr(tools.httpx, "AsyncClient", Client)
    out = await tools.nearby_places.coroutine("CP mirror test", "hospital")
    assert posted[:2] == list(tools._OVERPASS_URLS[:2]) and "City Hospital" in out


async def test_nearby_places_falls_back_to_nominatim_when_overpass_is_down(monkeypatch):
    """Every Overpass mirror answers 200 with an HTML error page (seen live): use Nominatim."""
    gets = []

    class Resp:
        def __init__(self, data=None):
            self._d = data

        def raise_for_status(self):
            pass

        def json(self):
            if self._d is None:
                raise ValueError("Expecting value: line 1 column 1 (char 0)")
            return self._d

    class Client:
        def __init__(self, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, **k):
            gets.append(k)
            if "viewbox" in k["params"]:
                assert k["headers"]["User-Agent"] and k["params"]["bounded"] == 1
                return Resp([{"lat": "12.92", "lon": "77.64", "name": "Sowbhagya Fuel Station"}])
            return Resp([{"lat": "12.9352", "lon": "77.6245", "display_name": "Koramangala"}])

        async def post(self, url, **k):
            return Resp(None)

    async def no_sleep(_):
        pass

    monkeypatch.setattr(tools.httpx, "AsyncClient", Client)
    monkeypatch.setattr(tools.asyncio, "sleep", no_sleep)
    out = await tools.nearby_places.coroutine("Koramangala fallback test", "fuel")
    assert "PLACE|Sowbhagya Fuel Station|12.92|77.64" in out and len(gets) == 2
