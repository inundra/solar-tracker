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


def _gif(n: int) -> bytes:
    import io

    from PIL import Image

    frames = [Image.new("RGB", (128, 96), (0, 40 * (i + 1), 0)) for i in range(n)]  # distinct, or PIL merges them
    out = io.BytesIO()
    frames[0].save(out, format="GIF", save_all=True, append_images=frames[1:], duration=250, loop=0)
    return out.getvalue()


def test_label_frames_writes_a_date_on_every_frame():
    import io

    from PIL import Image

    p = params.load()
    out = Image.open(io.BytesIO(timelapse.label_frames(_gif(3), ["2024-01", "2024-03", "2024-04"], p)))
    assert out.n_frames == 3
    for i in range(3):
        out.seek(i)
        corner = out.convert("RGB").crop((0, 0, 40, 20)).getcolors(10000)
        assert any(c == (255, 255, 255) for _, c in corner)  # white text on the label box
        assert out.convert("RGB").getpixel((120, 90)) == (0, 40 * (i + 1), 0)  # rest of the frame untouched


def test_label_frames_refuses_a_count_mismatch():
    with pytest.raises(ValueError, match="3 frames"):
        timelapse.label_frames(_gif(3), ["2024-01", "2024-02"], params.load())


@pytest.mark.ee
def test_video_url_ee():
    ee_client.init()
    site = sites.get("tismana_1")
    url = timelapse.video_url(site, {"2024-07": ["20240704T093041_20240704T093036_T34TFQ"]}, params.load())
    assert url.startswith("https://")
