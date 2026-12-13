"""Renderer contracts for the Pages video step. Spec: PIPE-PAGES-R068.

Every test here runs on the pure surface of ``scripts/render_repo_video.py``:
no voice model, no browser, no network. The heavy imports stay inside the
functions that render, which is what makes these contracts cheap enough to
run on every commit.
"""

# spec: PIPE-PAGES-R068

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import render_repo_video as rrv

TEMPLATE = Path(__file__).parents[1] / "templates/video/explainer_scene.html"


def _script(**over):
    data = {
        "topic": "t",
        "voice": "af_heart",
        "speed": 165,
        "sentences": [{"beat": "hook", "text": "One sentence."}, {"beat": "use", "text": "Another sentence here."}],
    }
    data.update(over)
    return data


# Spec: PIPE-PAGES-R068.1 -- the renderer validates the committed video source
# and refuses every defect it can name; the row's row-test entry in
# specs/ecosystem-pages-parity/test-spec.md maps every validation test.
# spec: PIPE-PAGES-R068.1
def test_validate_script_accepts_the_committed_shape() -> None:
    sentences = rrv.validate_script(_script())
    assert [s["text"] for s in sentences] == ["One sentence.", "Another sentence here."]
    assert sentences[0]["beat"] == "hook"


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"sentences": []},
        {"sentences": "one sentence"},
        {"sentences": [{"text": ""}]},
        {"sentences": [{"text": 3}]},
        {"sentences": [{"text": "ok", "beat": 7}]},
        [{"text": "ok"}],
    ],
)
def test_validate_script_refuses_a_defective_source(data) -> None:
    with pytest.raises(rrv.VideoRefusal):
        rrv.validate_script(data)


def test_validate_script_refuses_more_sentences_than_the_ceiling() -> None:
    many = {"sentences": [{"text": f"sentence {i}"} for i in range(rrv.MAX_SENTENCES + 1)]}
    with pytest.raises(rrv.VideoRefusal, match="ceiling"):
        rrv.validate_script(many)


def test_validate_scene_checks_every_palette_slot() -> None:
    scene = rrv.validate_scene(
        {
            "title": "Repo",
            "palette": {
                "bg1": "#0b1026",
                "bg2": "#1b2a6b",
                "accent": "#ffd166",
                "subject": "#ff9f43",
                "text": "#f5f7ff",
            },
        }
    )
    assert scene["title"] == "Repo"
    bad = {
        "title": "Repo",
        "palette": {"bg1": "#0b1026", "bg2": "#1b2a6b", "accent": "gold", "subject": "#ff9f43", "text": "#f5f7ff"},
    }
    with pytest.raises(rrv.VideoRefusal, match="palette\\[accent\\]"):
        rrv.validate_scene(bad)
    with pytest.raises(rrv.VideoRefusal):
        rrv.validate_scene({"palette": {}})


# Spec: PIPE-PAGES-R068.2 -- every beat is measured from the synthesized voice,
# and the scene paints as a pure function of time; the row's row-test entry maps
# the beat, bed and scene tests.
# spec: PIPE-PAGES-R068.2
def test_word_spans_cover_the_sentence_and_follow_syllables() -> None:
    spans = rrv.word_spans("Ships broadcast where they are.", 1.0, 3.0)
    assert spans[0]["start"] == 1.0
    assert spans[-1]["end"] == 3.0
    assert all(a["end"] == b["start"] for a, b in zip(spans, spans[1:]))
    assert all(a["end"] > a["start"] for a in spans)
    assert rrv.word_spans("", 0.0, 1.0) == []


def test_build_beats_measures_one_span_per_sentence() -> None:
    beats = rrv.build_beats(_script()["sentences"], [1.5, 2.25], rrv.SENTENCE_GAP_SECONDS)
    assert beats["duration"] == pytest.approx(1.5 + rrv.SENTENCE_GAP_SECONDS + 2.25)
    first, second = beats["sentences"]
    assert first["start"] == 0.0
    assert second["start"] == pytest.approx(1.5 + rrv.SENTENCE_GAP_SECONDS)
    for word in second["words"]:
        assert second["start"] <= word["start"] < word["end"] <= second["end"]
    with pytest.raises(rrv.VideoRefusal):
        rrv.build_beats(_script()["sentences"], [1.0], rrv.SENTENCE_GAP_SECONDS)
    with pytest.raises(rrv.VideoRefusal):
        rrv.build_beats(_script()["sentences"], [0.0], rrv.SENTENCE_GAP_SECONDS)


def test_the_bed_is_a_pure_function_of_its_arguments() -> None:
    a = rrv.synth_bed(2.0, sample_rate=8000)
    b = rrv.synth_bed(2.0, sample_rate=8000)
    assert a == b
    assert len(a) == 16000
    assert all(-1.0 <= sample <= 1.0 for sample in a)
    assert rrv.synth_bed(2.0, sample_rate=8000, seed=9) != a
    with pytest.raises(rrv.VideoRefusal):
        rrv.synth_bed(0.0)


def test_frame_times_and_manifest_carry_the_tail() -> None:
    beats = rrv.build_beats(_script()["sentences"], [1.5, 2.25], rrv.SENTENCE_GAP_SECONDS)
    times = rrv.frame_times(beats["duration"] + rrv.TAIL_SECONDS, 30)
    assert len(times) == round((beats["duration"] + rrv.TAIL_SECONDS) * 30)
    assert times[-1] < beats["duration"] + rrv.TAIL_SECONDS
    manifest = rrv.manifest_for({"title": "Repo", "palette": {}}, beats)
    assert manifest["duration"] == pytest.approx(beats["duration"] + rrv.TAIL_SECONDS)
    assert manifest["beats"] == beats["sentences"]


def test_ffmpeg_argument_builders_refuse_a_bad_grid() -> None:
    with pytest.raises(rrv.VideoRefusal):
        rrv.audit_args("a%03d.png", Path("audit.jpg"), 0, 4)
    args = rrv.encode_args(60, 30, 1920, 1080, 18, Path("mix.wav"), Path("final.mp4"))
    assert args[0] == "ffmpeg"
    assert "-shortest" in args
    assert Path(args[-1]) == Path("final.mp4")


def test_main_skips_a_repository_without_a_video_source(tmp_path) -> None:
    assert rrv.main(["--repo-root", str(tmp_path), "--out-dir", str(tmp_path / "out")]) == 0


def test_main_refuses_an_unreadable_or_defective_source(tmp_path) -> None:
    video = tmp_path / "docs" / "video"
    video.mkdir(parents=True)
    (video / "script.json").write_text(json.dumps(_script(sentences=[])), encoding="utf-8")
    assert rrv.main(["--repo-root", str(tmp_path), "--out-dir", str(tmp_path / "out"), "--validate-only"]) == 2
    (video / "script.json").write_text("{not json", encoding="utf-8")
    (video / "scene.json").write_text("{}", encoding="utf-8")
    assert rrv.main(["--repo-root", str(tmp_path), "--out-dir", str(tmp_path / "out"), "--validate-only"]) == 2


def test_main_validates_a_committed_source_without_heavy_inputs(tmp_path) -> None:
    video = tmp_path / "docs" / "video"
    video.mkdir(parents=True)
    (video / "script.json").write_text(json.dumps(_script()), encoding="utf-8")
    (video / "scene.json").write_text(
        json.dumps(
            {
                "title": "Repo",
                "palette": {
                    "bg1": "#0b1026",
                    "bg2": "#1b2a6b",
                    "accent": "#ffd166",
                    "subject": "#ff9f43",
                    "text": "#f5f7ff",
                },
            }
        ),
        encoding="utf-8",
    )
    assert rrv.main(["--repo-root", str(tmp_path), "--out-dir", str(tmp_path / "out"), "--validate-only"]) == 0


def test_the_scene_template_is_a_pure_function_of_time() -> None:
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "__MANIFEST_JSON__" in text
    assert "window.renderAtTime" in text
    assert "window.__ASSETS_READY = true" in text
    for forbidden in ("Date.now", "Math.random", "setTimeout", "setInterval", "performance.now"):
        assert forbidden not in text
