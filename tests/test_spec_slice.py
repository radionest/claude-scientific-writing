import pytest

from lib.spec_slice import candidates, outline, slice_spec, main

SPEC = "\n".join((
    "# Spec: Отчёт",                                            # 1
    "",                                                         # 2
    "genre: report",                                            # 3
    "Решения: Отчёт.decisions.md · Конвейер: Отчёт.pipeline.md",  # 4
    "",                                                         # 5
    "## Принципы работы",                                       # 6
    "Читатель знает стандарт; новость — различие групп.",       # 7
    "",                                                         # 8
    "## Разделы",                                               # 9
    "### Введение",                                             # 10
    "Вопрос читателя: зачем это читать.",                       # 11
    "",                                                         # 12
    "Второй абзац введения — мост к методам.",                  # 13
    "",                                                         # 14
    "### Методы",                                               # 15
    "Вопрос: как исследовали.",                                 # 16
    "",                                                         # 17
    "#### Забор материала",                                     # 18
    "Детали протокола забора.",                                 # 19
    "",                                                         # 20
    "### Результаты",                                           # 21
    "Вопрос: что нашли.",                                       # 22
    "",                                                         # 23
    "Главный результат с числами.",                             # 24
    "",                                                         # 25
    "### Обсуждение",                                           # 26
    "Вопрос: что это значит.",                                  # 27
    "",                                                         # 28
    "## Конвейер выгрузки",                                     # 29
    "guard: not_built",                                         # 30
    "",                                                         # 31
    "## Канонические термины",                                  # 32
    "- эталонная модель (запрещено: мастер-модель)",            # 33
    "",                                                         # 34
    "## Защищённые формулировки",                               # 35
    "- Различие значимо при p < 0.05.",                         # 36
))


def _write(tmp_path):
    p = tmp_path / "doc.spec.md"
    p.write_text(SPEC, encoding="utf-8")
    return p


MARKS = ("<!-- преамбула -->", "<!-- глобальный раздел -->",
         "<!-- сосед сверху: только для моста -->", "<!-- раздел задачи -->",
         "<!-- сосед снизу: только для моста -->")


def test_slice_composition_for_task_section():
    sliced = slice_spec(SPEC, "Методы")
    assert sliced is not None
    assert "# Spec: Отчёт" in sliced          # preamble
    assert "## Принципы работы" in sliced     # rides in the preamble
    assert "## Канонические термины" in sliced
    assert "## Защищённые формулировки" in sliced
    assert "<!-- раздел задачи -->\n### Методы" in sliced
    assert "#### Забор материала" in sliced   # inside the task extent
    assert "Детали протокола забора." in sliced
    assert "Вопрос читателя: зачем это читать." in sliced   # neighbour above, first para
    assert "### Результаты" in sliced                       # neighbour below heading
    assert "Вопрос: что нашли." in sliced                   # ... and its first para
    assert "## Разделы" not in sliced
    assert "## Конвейер выгрузки" not in sliced and "guard: not_built" not in sliced
    assert "Второй абзац введения" not in sliced            # neighbour = one paragraph
    assert "Главный результат с числами." not in sliced
    assert "### Обсуждение" not in sliced                   # not a neighbour of Методы


def test_parts_come_in_fixed_order_with_markers():
    sliced = slice_spec(SPEC, "Методы")
    assert sliced is not None
    pos = [sliced.index(m) for m in MARKS]
    assert pos == sorted(pos)


def test_neighbour_is_heading_plus_first_paragraph_only():
    sliced = slice_spec(SPEC, "Обсуждение")
    assert sliced is not None
    assert "<!-- сосед сверху: только для моста -->\n### Результаты" in sliced
    assert "Вопрос: что нашли." in sliced
    assert "Главный результат с числами." not in sliced
    assert "<!-- сосед снизу: только для моста -->" not in sliced  # last section


def test_level4_task_ends_at_next_level3_heading():
    sliced = slice_spec(SPEC, "Забор материала")
    assert sliced is not None
    assert "<!-- раздел задачи -->\n#### Забор материала" in sliced
    assert "Детали протокола забора." in sliced
    assert "Вопрос: что нашли." not in sliced      # the ### heading ends the extent
    assert "Вопрос: как исследовали." not in sliced  # parent body is not the task
    assert "<!-- сосед сверху: только для моста -->" not in sliced
    assert "<!-- сосед снизу: только для моста -->" not in sliced  # no same-level section


def test_no_match_returns_none_and_candidates_list_titles():
    assert slice_spec(SPEC, "Выводы") is None
    assert candidates(SPEC, "Выводы") == []
    assert candidates(SPEC, "Метод") == ["Методы"]
    assert candidates(SPEC, "ы") == ["Принципы работы", "Разделы", "Методы",
                                     "Результаты", "Конвейер выгрузки",
                                     "Канонические термины", "Защищённые формулировки"]


def test_outline_returns_level_title_bytes():
    mini = "## A\nтело\n\n## B\nконец\n"
    assert outline(mini) == [
        (2, "A", len("## A\nтело\n".encode("utf-8"))),      # extent: lines 1-3
        (2, "B", len("## B\nконец".encode("utf-8"))),       # last section: to EOF
    ]


def test_spec_without_razdeli_uses_first_level_two_heading():
    src = "\n".join((
        "# Spec: Короткий",
        "",
        "genre: report",
        "",
        "## Принципы работы",
        "Короткий отчёт без разделов.",
        "",
        "## Задача",
        "Тело задачи.",
    ))
    sliced = slice_spec(src, "Задача")
    assert sliced is not None
    assert sliced.startswith("<!-- преамбула -->\n# Spec: Короткий")
    assert "<!-- сосед сверху: только для моста -->\n## Принципы работы" in sliced
    assert "Короткий отчёт без разделов." in sliced
    assert "<!-- раздел задачи -->\n## Задача\nТело задачи." in sliced
    assert "<!-- сосед снизу: только для моста -->" not in sliced


def test_neighbour_dense_list_stops_at_new_top_level_item():
    src = "\n".join((
        "# Spec: Плотные списки",
        "",
        "## Принципы работы",
        "Кратко.",
        "",
        "## Разделы",
        "### Подготовка",
        "Вопрос: как готовились.",
        "",
        "#### МКА",
        "",
        "- Первый пункт с переносом",
        "  продолжение первого пункта.",
        "- Источники: второй пункт.",
        "- Третий пункт.",
        "",
        "#### Ограничения",
        "Один абзац ограничений.",
    ))
    sliced = slice_spec(src, "Ограничения")
    assert sliced is not None
    assert "<!-- сосед сверху: только для моста -->\n#### МКА" in sliced
    assert "Первый пункт с переносом" in sliced      # the first item is the bridge
    assert "продолжение первого пункта." in sliced   # its indented continuation stays
    assert "Источники" not in sliced                 # a new top-level item ends it
    assert "Третий пункт" not in sliced


def test_neighbour_dense_numbered_list_stops_at_next_item():
    src = "\n".join((
        "# Spec: Нумерованный",
        "",
        "## Разделы",
        "### Фон",
        "Вопрос: что известно.",
        "",
        "#### Итоги",
        "",
        "1. Первый пункт нумерованного списка",
        "   продолжение первого пункта.",
        "2. Второй пункт.",
        "",
        "#### Выводы",
        "Тело выводов.",
    ))
    sliced = slice_spec(src, "Выводы")
    assert sliced is not None
    assert "1. Первый пункт нумерованного списка" in sliced
    assert "продолжение первого пункта." in sliced
    assert "2. Второй пункт." not in sliced


def test_preamble_section_slice_is_not_duplicated():
    src = "\n".join((
        "# Spec: Шаблон",
        "",
        "## Принципы работы",
        "Читатель знает стандарт; новость — различие групп.",
        "",
        "## Разделы",
        "### Методы",
        "Вопрос: как исследовали.",
        "",
        "## Конвейер выгрузки",
        "guard: not_built",
        "",
        "## Защищённые формулировки",
        "- Различие значимо.",
    ))
    sliced = slice_spec(src, "Принципы работы")
    assert sliced is not None
    assert sliced.count("Читатель знает стандарт") == 1  # preamble carries it, no task part
    assert "<!-- раздел задачи -->" not in sliced
    assert "## Разделы" not in sliced
    assert "guard: not_built" not in sliced              # pipeline section never travels
    assert "- Различие значимо." in sliced               # neighbour = first peer outside


def test_registry_files_are_not_sliced(tmp_path, capsys):
    for name in ("doc.decisions.md", "doc.pipeline.md"):
        p = tmp_path / name
        p.write_text("## Задача\nТело задачи.\n", encoding="utf-8")
        assert main([str(p), "--section", "Задача"]) == 2
        assert "реестр/конвейер: срез не выполняется" in capsys.readouterr().err
    p = tmp_path / "doc.spec.md"
    p.write_text("## Задача\nТело задачи.\n", encoding="utf-8")
    assert main([str(p), "--section", "Задача"]) == 0  # a regular spec is not affected


def test_cli_slice_stdout_stderr_and_exit(tmp_path, capsys):
    p = _write(tmp_path)
    assert main([str(p), "--section", "Методы"]) == 0
    cap = capsys.readouterr()
    assert "<!-- раздел задачи -->" in cap.out
    # N in stderr is the byte size of the whole assembled slice (stdout), not of the bare section
    assert cap.err == f"spec_slice: раздел «Методы» — {len(cap.out.encode('utf-8'))} B\n"
    section_only = len("\n".join(SPEC.splitlines()[14:20]).encode("utf-8"))
    assert len(cap.out.encode("utf-8")) > section_only


def test_cli_outline(tmp_path, capsys):
    p = _write(tmp_path)
    assert main([str(p), "--outline"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == f"1 Spec: Отчёт — {len(SPEC.encode('utf-8'))} B"
    assert any(l.startswith("3 Методы — ") for l in lines)


def test_cli_ambiguous_or_missing_section_exits_2(tmp_path, capsys):
    p = _write(tmp_path)
    assert main([str(p), "--section", "ы"]) == 2
    err = capsys.readouterr().err
    assert "кандидаты" in err
    for title in ("Методы", "Результаты", "Защищённые формулировки"):
        assert title in err
    assert main([str(p), "--section", "Выводы"]) == 2
    assert "не найден" in capsys.readouterr().err


def test_cli_usage_and_missing_file_exit_2(tmp_path):
    p = _write(tmp_path)
    with pytest.raises(SystemExit) as exc:
        main([str(p)])  # neither option
    assert exc.value.code == 2
    with pytest.raises(SystemExit) as exc:
        main([str(p), "--section", "Методы", "--outline"])  # both options
    assert exc.value.code == 2
    assert main([str(tmp_path / "nope.spec.md"), "--outline"]) == 2
