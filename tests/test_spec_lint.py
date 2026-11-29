import json
from dataclasses import asdict

from lib.spec_lint import lint_spec, main

FIELDS = {"file", "line", "col", "id", "severity", "message", "matched"}


def _hits(source, rid):
    return [f for f in lint_spec(source) if f.id == rid]


def test_iso_date_issue_and_bare_hash_are_provenance():
    source = "\n".join((
        "Правка от 2026-01-15.",
        "Как решили в issue #587.",
        "См. #542 — договорились.",
    ))
    hits = [f for f in lint_spec(source) if f.id == "spec-provenance"]
    assert [f.line for f in hits] == [1, 2, 3]
    assert all(f.severity == "warn" for f in hits)
    assert hits[0].matched == "2026-01-15" and hits[0].col == 11


def test_round_and_reviewer_codes_are_provenance():
    for code in ("RFA8-31", "NIR3-07"):
        hits = _hits(f"Раунд {code}: правки.", "spec-provenance")
        assert len(hits) == 1
        assert "раунд" in hits[0].message


def test_medical_codes_with_digits_stay_silent():
    source = "\n".join((
        "Критерии отбора по ICD-10 и DSM-5.",
        "Когорта наблюдения COVID-19 описана в методах.",
        "Диагноз SARS-CoV-2 подтверждён ПЦР.",
    ))
    assert lint_spec(source) == []


def test_temporal_comparison_with_date_stays_silent():
    source = "\n".join((
        "Не описывать наблюдения раньше 2019 года.",
        "Случаи раньше 01.03.2020 исключены из выборки.",
        "Когорта раньше мая не описывается.",
        "Период прежде 12 месяцев наблюдения не печатается.",
        "Правки раньше, чем 2019 года, не описываются.",
        "Показатель раньше, чем через 12 месяцев, не моделировался.",
        "Считай признак прежде чем печатать таблицу.",
        "Наблюдения раньше весны не описываются.",
        "Срезы раньше осени не выгружаются.",
        "Когорта раньше зимы не печатается.",
        "Данные раньше лета не моделировались.",
    ))
    assert lint_spec(source) == []


def test_capitalized_past_state_verb_is_removed():
    for line in ("Раньше перечислялись исходы.", "Изъято из раздела.", "Снят с публикации."):
        hits = _hits(line, "spec-removed")
        assert len(hits) == 1 and hits[0].severity == "warn", line


def test_decision_words_are_provenance():
    source = "\n".join((
        "Владелец выбрал формулировку.",
        "Замечание отклонено рецензентом.",
        "Соавтор предложил перенести раздел.",
    ))
    hits = [f for f in lint_spec(source) if f.id == "spec-provenance"]
    assert sorted(f.line for f in hits) == [1, 2, 3]


def test_legitimate_codes_and_roles_stay_silent():
    source = "\n".join((
        "Протокол № 02 от 24.01.2024 утверждён.",
        "Секция {#sec-intro} остаётся на месте.",
        "Ссылки: fig1 и tbl2 оформлены по паспорту.",
        "Срезы МРТ1..МРТk описаны в методах.",
        "Редактор и автор согласовали паспорт.",
    ))
    assert lint_spec(source) == []


def test_removal_and_past_state_verb_is_removed():
    source = "\n".join((
        "Абзац изъято правкой от мая.",
        "Этот абзац прежде описывал критерии.",
        "Здесь раньше перечислялись исходы.",
        "Остался бывший абзац про группы.",
        "Заголовок снят с раздела.",
    ))
    hits = [f for f in lint_spec(source) if f.id == "spec-removed"]
    assert sorted(f.line for f in hits) == [1, 2, 3, 4, 5]
    assert all(f.severity == "warn" for f in hits)


def test_negation_and_return_phrases_stay_silent():
    source = "\n".join((
        "Числа не печатаются в подписях.",
        "Случай не входит в классы «Не описывать».",
        "Не описывать: сроки госпитализации.",
        "Признак возвращается при пропусках данных.",
    ))
    assert lint_spec(source) == []


def test_pipeline_mechanics_flagged_info_and_exit_zero(tmp_path, capsys):
    source = "\n".join((
        "Раздел зависит от гвард-чанка выгрузки.",
        "Рендер выполняет скрипт после сборки.",
        "Числа приходят из `{python}`-вставок.",
    ))
    hits = lint_spec(source)
    assert {f.id for f in hits} == {"spec-pipeline"}
    assert all(f.severity == "info" for f in hits)
    p = tmp_path / "doc.spec.md"
    p.write_text(source, encoding="utf-8")
    assert main([str(p)]) == 0  # info findings do not gate


def test_size_finding_when_over_max_bytes():
    assert lint_spec("слово\n" * 3) == []
    big = "слово\n" * 20
    hits = [f for f in lint_spec(big, max_bytes=50) if f.id == "spec-size"]
    assert len(hits) == 1  # exactly one, at line 1
    assert hits[0].line == 1 and hits[0].severity == "info"
    assert hits[0].matched == str(len(big.encode("utf-8")))
    assert "50" in hits[0].message


def test_cli_max_bytes_flag(tmp_path, capsys):
    p = tmp_path / "doc.spec.md"
    p.write_text("x" * 80, encoding="utf-8")
    assert main([str(p), "--max-bytes", "10", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [f["id"] for f in out] == ["spec-size"]
    assert out[0]["matched"] == "80"


def test_fenced_chunks_are_not_scanned():
    for fence in ("```", "~~~"):
        source = "\n".join((
            "Чистая преамбула.",
            fence,
            "Правка 2026-01-15 (issue #587, RFA8-31).",
            "Изъято, гвард-чанк, рендер, `{python}`.",
            fence,
            "Хвост тоже чист.",
        ))
        assert lint_spec(source) == [], fence


def test_lint_ok_suppresses_only_its_own_id_on_its_line():
    source = "\n".join((
        "Абзац изъято правкой, дата 2026-01-05. <!-- lint-ok: spec-provenance -->",
        "Список раньше находился здесь. <!-- lint-ok: spec-removed -->",
    ))
    hits = lint_spec(source)
    assert [(f.id, f.line) for f in hits] == [("spec-removed", 1)]


def test_finding_carries_exactly_the_seven_fields():
    f = _hits("Правка от 2026-01-15.", "spec-provenance")[0]
    assert set(asdict(f)) == FIELDS


def test_cli_missing_file_exits_2(tmp_path, capsys):
    assert main([str(tmp_path / "nope.spec.md")]) == 2
    assert "не читается" in capsys.readouterr().err


def test_cli_json_flat_array_of_seven_field_dicts(tmp_path, capsys):
    p = tmp_path / "doc.spec.md"
    p.write_text("Правка 2026-01-15.\n", encoding="utf-8")
    assert main([str(p), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert isinstance(out, list) and len(out) == 1
    assert set(out[0]) == FIELDS
    assert out[0]["file"] == str(p)
    assert out[0]["id"] == "spec-provenance" and out[0]["severity"] == "warn"


def test_summary_line_lives_only_on_stderr(tmp_path, capsys):
    p = tmp_path / "doc.spec.md"
    p.write_text("Правка 2026-01-15.\nЕщё дата 2026-02-20.\n", encoding="utf-8")
    assert main([str(p)]) == 1
    cap = capsys.readouterr()
    assert "строк с находками" not in cap.out
    assert "B; строк с находками: spec-provenance 2" in cap.err
    clean = tmp_path / "clean.spec.md"
    clean.write_text("Действующее состояние раздела.\n", encoding="utf-8")
    assert main([str(clean)]) == 0
    assert "строк с находками: нет" in capsys.readouterr().err


def test_decisions_and_pipeline_files_are_not_linted(tmp_path, capsys):
    for name in ("doc.decisions.md", "doc.pipeline.md"):
        p = tmp_path / name
        p.write_text("Правка 2026-01-15, issue #587, изъято, гвард-чанк.\n", encoding="utf-8")
        assert main([str(p), "--json"]) == 0
        cap = capsys.readouterr()
        assert json.loads(cap.out) == []
        assert "проверок нет" in cap.err


def test_text_output_uses_the_lint_prose_line_format(tmp_path, capsys):
    p = tmp_path / "doc.spec.md"
    p.write_text("Правка 2026-01-15.\n", encoding="utf-8")
    assert main([str(p)]) == 1
    line = capsys.readouterr().out.strip().splitlines()[0]
    assert line.startswith(f"{p}:1:8 [warn] spec-provenance — ")
    assert line.endswith("«2026-01-15»") and "  «" in line
