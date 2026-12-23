import base64
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import workflows  # noqa: E402
from server.app import resolve_static  # noqa: E402
from server.schemas import PNG_MAGIC, ValidationError, parse_generate, snap_side  # noqa: E402

TINY_PNG = base64.b64encode(PNG_MAGIC + b"rest").decode()


def test_snap_side_rounds_down_to_16_and_clamps():
    assert snap_side(1030) == 1024
    assert snap_side(10) == 256
    assert snap_side(99999) == 2048


def test_snap_side_rejects_garbage():
    with pytest.raises(ValidationError):
        snap_side("abc")


def test_empty_prompt_rejected():
    with pytest.raises(ValidationError):
        parse_generate({"prompt": "   "})


def test_unknown_model_rejected():
    with pytest.raises(ValidationError):
        parse_generate({"prompt": "a cat", "model": "nope"})


def test_non_png_photo_rejected():
    bad = "data:image/png;base64," + base64.b64encode(b"not a png").decode()
    with pytest.raises(ValidationError):
        parse_generate({"prompt": "edit", "image": bad})


def test_random_seed_when_missing_and_fixed_when_given():
    assert parse_generate({"prompt": "a cat"}).seed > 0
    assert parse_generate({"prompt": "a cat", "seed": 42}).seed == 42


def test_valid_photo_is_decoded():
    req = parse_generate({"prompt": "edit", "image": "data:image/png;base64," + TINY_PNG})
    assert req.image_png is not None and req.image_png.startswith(PNG_MAGIC)


def test_fast_graph_uses_4step_lora_and_four_sigmas():
    g = workflows.text_to_image("fast", "a cat", "", 1024, 1024, 7)
    assert g["21"]["inputs"]["lora_name"] == workflows.LORA_4STEP
    assert g["34"]["inputs"]["sigmas"] == workflows.SIGMAS_4STEP
    assert g["32"]["inputs"]["noise_seed"] == 7


def test_quality_graph_has_no_step_lora_and_25_steps():
    g = workflows.text_to_image("quality", "a cat", "bad", 1024, 1024, 7)
    assert "21" not in g
    assert g["36"]["inputs"]["steps"] == 25
    assert g["31"]["inputs"]["text"] == "bad"


def test_graph_references_only_existing_nodes():
    for g in (workflows.text_to_image("fast", "x", "", 512, 512, 1),
              workflows.text_to_image("quality", "x", "", 512, 512, 1),
              workflows.edit_image("x", "photo.png", 1),
              workflows.edit_image("x", "photo.png", 1, "quality")):
        for node in g.values():
            for value in node["inputs"].values():
                if isinstance(value, list):
                    assert value[0] in g, f"dangling link {value}"


def test_static_resolver_blocks_path_traversal():
    assert resolve_static("/index.html") is not None
    assert resolve_static("/../server/config.py") is None
    assert resolve_static("/..%2fserver/config.py") is None


def test_graphs_never_write_to_output_folder():
    for g in (workflows.text_to_image("fast", "x", "", 512, 512, 1),
              workflows.edit_image("x", "photo.png [temp]", 1)):
        classes = {n["class_type"] for n in g.values()}
        assert "SaveImage" not in classes
        assert "PreviewImage" in classes


def test_purge_temp_ignores_unsafe_names(tmp_path, monkeypatch):
    from dataclasses import replace

    from server import files
    monkeypatch.setattr(files, "CONFIG", replace(files.CONFIG, comfy_dir=tmp_path))
    (tmp_path / "temp").mkdir()
    victim = tmp_path / "temp" / "a.png"
    victim.write_bytes(b"x")
    outside = tmp_path / "keep.txt"
    outside.write_text("keep")
    files.purge_temp("../keep.txt")
    assert outside.exists()
    files.purge_temp("a.png")
    assert not victim.exists()


def test_save_download_writes_only_to_output(tmp_path, monkeypatch):
    from dataclasses import replace

    from server import files
    monkeypatch.setattr(files, "CONFIG", replace(files.CONFIG, comfy_dir=tmp_path))
    saved = files.save_download(PNG_MAGIC + b"x", 42)
    assert saved.parent == tmp_path / "output" and saved.name.startswith("moss_42_")


def _gallery_in(tmp_path, monkeypatch):
    from dataclasses import replace

    from server import gallery
    monkeypatch.setattr(gallery, "CONFIG", replace(gallery.CONFIG, comfy_dir=tmp_path))
    out = tmp_path / "output"
    out.mkdir()
    return gallery, out


def test_gallery_lists_newest_first_and_only_images(tmp_path, monkeypatch):
    import os
    gallery, out = _gallery_in(tmp_path, monkeypatch)
    (out / "old.png").write_bytes(b"1")
    (out / "new.png").write_bytes(b"22")
    (out / "notes.txt").write_text("not an image")
    os.utime(out / "old.png", (1, 1))
    assert [i.name for i in gallery.list_images()] == ["new.png", "old.png"]


def test_gallery_delete_only_removes_images_in_folder(tmp_path, monkeypatch):
    gallery, out = _gallery_in(tmp_path, monkeypatch)
    (out / "a.png").write_bytes(b"1")
    (tmp_path / "secret.png").write_bytes(b"keep")
    assert gallery.delete("../secret.png") is False
    assert (tmp_path / "secret.png").exists()
    assert gallery.delete("notes.txt") is False
    assert gallery.delete("a.png") is True and not (out / "a.png").exists()


def test_video_graph_is_consistent_and_uses_temporary_prefix():
    from server.config import TMP_PREFIX
    g = workflows.image_to_video("a cat walks", "", "photo.png [temp]", 832, 480, 2, 5)
    for node in g.values():
        for value in node["inputs"].values():
            if isinstance(value, list):
                assert value[0] in g
    assert g["56"]["inputs"]["length"] == 49 and g["56"]["inputs"]["start_image"] == ["2", 0]
    assert g["60"]["inputs"]["filename_prefix"].startswith(TMP_PREFIX)
    assert g["55"]["inputs"]["text"] == workflows.WAN_NEGATIVE


def test_text_to_video_has_no_start_image():
    g = workflows.image_to_video("a cat walks", "", None, 832, 480, 3, 5)
    assert "start_image" not in g["56"]["inputs"] and g["56"]["inputs"]["length"] == 73


def test_video_sides_snap_to_32_and_duration_is_bounded():
    req = parse_generate({"prompt": "x", "kind": "video", "width": 840, "height": 490, "seconds": 3})
    assert (req.width, req.height, req.seconds) == (832, 480, 3)
    with pytest.raises(ValidationError):
        parse_generate({"prompt": "x", "kind": "video", "seconds": 60})
    with pytest.raises(ValidationError):
        parse_generate({"prompt": "x", "seconds": "abc", "kind": "video"})


def test_gallery_hides_temporary_renders(tmp_path, monkeypatch):
    gallery, out = _gallery_in(tmp_path, monkeypatch)
    (out / "moss_tmp_video_00001_.mp4").write_bytes(b"x")
    (out / "moss_1_a.mp4").write_bytes(b"x")
    assert [i.name for i in gallery.list_images()] == ["moss_1_a.mp4"]
    assert gallery.resolve("moss_tmp_video_00001_.mp4") is None


def test_balanced_mode_uses_16_steps_for_images_and_edits():
    t2i = workflows.text_to_image("balanced", "x", "", 1024, 1024, 1)
    edit = workflows.edit_image("x", "p.png", 1, "balanced")
    assert t2i["36"]["inputs"]["steps"] == 16 and edit["36"]["inputs"]["steps"] == 16
    assert workflows.text_to_image("quality", "x", "", 1024, 1024, 1)["36"]["inputs"]["steps"] == 25
    assert "balanced" in workflows.MODELS


def test_edit_with_original_reference_adds_second_image():
    g = workflows.edit_image("fix the hair", "a.png [temp]", 1, "fast", "b.png [temp]")
    inputs = g["30"]["inputs"]
    assert inputs["images.image_0"] == ["2", 0] and inputs["images.image_1"] == ["5", 0]
    assert inputs["prompt"].startswith(workflows.REFERENCE_HINT)
    assert "images.image_1" not in workflows.edit_image("x", "a.png [temp]", 1)["30"]["inputs"]
