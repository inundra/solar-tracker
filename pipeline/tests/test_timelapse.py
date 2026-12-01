import pytest

from src import ee_client, params, sites, timelapse
from tests.test_stage import frame, s1, s2


def test_monthly_ids_uses_clear_s2_obs_only():
    rows = [s2("2024-01-05", 0.8, 0.1), s2("2024-01-20", 0.7, 0.1), s2("2024-02-03", None, None, obs=False),
            s2("2024-03-10", 0.5, 0.3), s1("2024-02-10", 2.0)]
    m = timelapse.monthly_ids(frame(rows))
    assert m == {"2024-01": ["img_2024-01-05", "img_2024-01-20"], "2024-03": ["img_2024-03-10"]}  # cloudy Feb skipped
    assert timelapse.monthly_ids(frame(rows).iloc[0:0]) == {}


def test_params_block():
    t = params.load()["timelapse"]
    assert {"fps", "dimensions", "vis_max", "buffer_m"} <= set(t)


@pytest.mark.ee
def test_video_url_ee():
    ee_client.init()
    site = sites.get("tismana_1")
    url = timelapse.video_url(site, {"2024-07": ["20240704T093041_20240704T093036_T34TFQ"]}, params.load())
    assert url.startswith("https://")
