"""Boilerplate chunks must be dropped from the v2 corpus."""

from scs_fkb.ingest_v2.chunking import _is_boilerplate


def test_navigation_menu_is_boilerplate() -> None:
    text = "菜单导航\n领导主站\n部门概况\n新闻资讯\n信息公开\n服务办事"
    assert _is_boilerplate(text)


def test_table_of_contents_is_boilerplate() -> None:
    text = "目 录\n第一篇 总则\n第一章 通则\n第二章 定义\n第三章 检验"
    assert _is_boilerplate(text)


def test_substantive_clause_is_not_boilerplate() -> None:
    text = (
        "第四条 渔业船员实行持证上岗制度。渔业船员应当按照本办法的规定接受培训，"
        "经考试或者考核合格、取得相应的渔业船员证书后，方可在渔业船舶上工作。"
    )
    assert not _is_boilerplate(text)
