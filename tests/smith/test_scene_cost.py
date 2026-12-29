"""The scene cost law (owner, 29 Dec 2026): stack rules, the project ceiling, and a budget that scales to the card."""
import pytest
from blagent.scene import cost


def test_stack_rules_name_the_crime_with_its_multiplier():
    v = cost.stack_violations('long_wall', 79_904, ['NODES', 'BEVEL', 'SUBSURF', 'DISPLACE', 'DISPLACE', 'NODES', 'SUBSURF'])
    assert [x['code'] for x in v] == ['SUBSURF_AFTER_NETWORK', 'DISPLACE_AFTER_NETWORK', 'DISPLACE_AFTER_NETWORK', 'SUBSURF_AFTER_NETWORK']
    assert all(x['ok'] is False and x['gate'] == 'G_SCENE_COST' for x in v)
    assert cost.stack_violations('long_wall', 79_904, ['NODES', 'BEVEL']) == []


def test_a_stack_that_multiplies_vertices_thousands_fold_is_a_crime_even_without_a_network():
    v = cost.stack_violations('stone_0000', 4_812, ['BEVEL', 'SUBSURF', 'DISPLACE'], evaluated=19_709_952)
    assert v[0]['code'] == 'VERTEX_MULTIPLIER' and v[0]['evidence']['multiplier'] == 4096
    assert cost.stack_violations('steps', 6, ['NODES', 'BEVEL', 'SUBSURF'], evaluated=104_736)      # x17456 on 6 faces: the multiplier names it


def test_budget_rows_fail_over_the_ceiling_and_warn_over_ten_million():
    c = dict(total_faces=31_000_000, objects=[dict(name='long_wall', base=6, evaluated=29_195_392, stack=['NODES', 'SUBSURF'])])
    rows = cost.cost_rows(c, vram_gb=24)
    bad = [r for r in rows if not r['ok']]
    assert any(r['code'] == 'OVER_CEILING' for r in bad) and any(r['code'] == 'SUBSURF_AFTER_NETWORK' for r in bad)
    assert all(r['gate'] == 'G_SCENE_COST' for r in rows)
    c2 = dict(total_faces=2_000_000, objects=[dict(name='x', base=6, evaluated=100, stack=['NODES'])])
    assert all(r['ok'] for r in cost.cost_rows(c2, vram_gb=12))
    assert cost.WARN_TEXT.startswith('SCENE COST') and 'GB' in cost.WARN_TEXT


def test_the_budget_scales_to_the_card():
    # 250 bytes a face, half the card for geometry: a 4 GB card holds 8 M faces, a 24 GB card 48 M
    c = dict(total_faces=9_000_000, objects=[])
    codes4 = [r['code'] for r in cost.cost_rows(c, vram_gb=4) if not r['ok']]
    assert 'OVER_VRAM' in codes4 and 'OVER_CEILING' not in codes4          # fine for the project ceiling, too much for a 4 GB card
    assert all(r['ok'] for r in cost.cost_rows(c, vram_gb=24))
    assert cost.fits(c['total_faces'], 4) is False and cost.fits(c['total_faces'], 8) is True
    assert cost.vram_gb(None) is None or cost.vram_gb(None) > 0              # no card readable -> None, never a crash (the GPU is off the bus today)


def test_the_save_guard_refuses_over_the_ceiling_and_allows_over_with_a_word(tmp_path, monkeypatch, capsys):
    import bpy
    from blagent.scene import save
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()                                           # 6 faces in a fresh scene
    monkeypatch.setattr(cost, 'CEILING', 4)                                     # a ceiling the cube breaks
    with pytest.raises(SystemExit):
        save.save(tmp_path / 'cube.blend', vram_gb=24)
    assert 'REFUSED to leave' in capsys.readouterr().out
    c = save.save(tmp_path / 'cube.blend', allow_over=True, vram_gb=24)
    assert c['total_faces'] == 6 and 'ALLOWED OVER BUDGET' in capsys.readouterr().out
    monkeypatch.setattr(cost, 'CEILING', 30_000_000)
    assert save.save(tmp_path / 'cube.blend', vram_gb=4)['total_faces'] == 6   # under the ceiling: no word, just the table
