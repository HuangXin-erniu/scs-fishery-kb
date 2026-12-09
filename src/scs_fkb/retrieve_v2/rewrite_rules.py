"""Deterministic domain query rewriting for the standard RAG arm.

The rewrite adds legal/practical synonyms only. It is deliberately not used by
the dump/acceptance arm or the public regression, so frozen Track A behaviour is
unchanged.
"""

from __future__ import annotations

RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("休渔", "禁渔", "出海", "船在港", "网在船上"),
        "禁渔期 船籍港 停泊 携带网具 认定 法律责任",
    ),
    (("渔业法", "新法", "旧法", "施行"), "法律适用 时间效力 从旧兼从轻 行政处罚"),
    (
        ("白海豚", "误捕", "保护动物", "野生动物"),
        "国家重点保护野生动物 水生野生动物 误捕 报告 处置",
    ),
    (("名录",), "重点保护水生野生动物名录 国家重点保护 广东省"),
    (
        ("违法所得", "渔获物", "从轻", "听证", "处罚", "罚则", "没收"),
        "行政处罚 没收 听证 期限 集体讨论 法律责任",
    ),
    (("三无",), "无船名船号 无船舶证书 无船籍港 认定 没收"),
    (
        ("日志", "作业类型", "刺网", "笼壶", "无证", "未按证"),
        "渔捞日志 填写 捕捞许可证 作业类型 变更 罚则",
    ),
    (("热浪", "死鱼", "污染", "赤潮"), "海洋环境污染 渔业水域 污染事故 报告 赤潮"),
    (("外籍渔船", "登临"), "专属经济区 登临检查 权限 程序"),
    (("油补", "补助资金", "虚报"), "渔业油价补贴 补助资金 虚报 追回"),
    (("禁用渔具", "网目", "鉴定", "缩水"), "禁用渔具 目录 网目尺寸 测量 认定"),
    (("渔情", "执法依据"), "渔情预报 证据 执法"),
    (
        ("夜航", "晚上", "夜间", "能见度", "避碰", "让路", "船多"),
        "瞭望 值班 号灯 避碰 航速 航行安全",
    ),
    (
        ("几年", "多久", "期限", "提前", "有效期", "到期"),
        "期限 有效期 届满 申请 延续",
    ),
    (
        ("罚多少", "怎么罚", "处罚", "罚款", "从轻", "减轻"),
        "罚则 罚款 法律责任 从轻 减轻",
    ),
    (
        ("程序", "流程", "步骤", "手续", "告知", "听证"),
        "程序 告知 听证 决定 送达",
    ),
    # Species and hydrology bridges: the corpus names the protected species and the
    # oceanographic products, while questions often use market or colloquial wording.
    # These rules only append domain terms; they never remove or rewrite the query.
    (
        ("鲎",),
        "鲎 中国鲎 保护动物 国家重点保护 名录 时间效力",
    ),
    (
        ("海马",),
        "海马 保护动物 野生动物 名录 捕捞 经营",
    ),
    (
        ("海温", "水温"),
        "海温 水温 渔场 变动 作业区 遥感",
    ),
    (
        ("海洋牧场",),
        "海洋牧场 用海 下网 休渔 管理",
    ),
    (
        ("轮机长", "大管轮"),
        "船员 职务 配备 空缺 临时 任职",
    ),
)


def rewrite_question(question: str) -> str:
    """Append domain synonyms when a rule matches; never removes original text."""
    extras: list[str] = []
    for keywords, terms in RULES:
        if any(keyword in question for keyword in keywords):
            extras.append(terms)
    if not extras:
        return question
    return question + " " + " ".join(extras)


__all__ = ["RULES", "rewrite_question"]
