# 引用来源与状态说明

辩论消息和 JSON 导出会保存结构化引用来源。系统区分定位符格式检查与有限的 URL 响应检查；这两者都不等于核实引用内容或事实。

| 界面状态 / 导出字段 | 含义 | 不代表 |
|---|---|---|
| 🟢 `verified: true` | URL 检查收到成功的 HTTP 响应 | 页面支持该引用、DOI 元数据匹配，或引用中的事实正确 |
| 🟡 `format_valid: true`, `verified` 为 false 或 null | 定位符格式通过检查，但有限 URL 检查没有确认响应：响应码为 400 及以上（`false`），或未检查（`null`：超出本次发言的预算或网络错误；检查关闭时为 `false`） | URL 一定可访问 |
| 🔴 `format_valid: false` | 定位符未通过当前格式检查 | 系统尝试过网络请求 |

URL 检查最多每次发言 4 次（先查发言脚注中论点和回应引用的来源），使用 HEAD，并在需要时回退到单字节 Range GET，超时为 5 秒。设置 `AGENTS_DEBATE_CITATION_CHECK=0` 可关闭。格式无效的定位符不会发起检查。HTTP 成功响应只更新 `verified` 的 URL 响应语义，不会验证页面内容、来源质量或论据真实性。

JSON 导出保留 `verified`（true、false 或表示未检查的 null）和 `format_valid` 两个机器可读字段，不导出依赖语言的 UI 标签。下游程序应保留两字段区别，不应把 `verified` 解释为事实核验。

## 实况页中的搜索状态

CLI 辩手的实况页会单独显示联网搜索是否关闭、无法确认、调用失败、未返回来源链接或返回了来源链接。这些状态依据 provider 暴露的工具事件；观察到搜索调用不代表结果已被引用，返回链接也不代表来源内容支持论点。引用 URL 检查与搜索状态分开显示，并且不核实事实准确性。

英文参考见 [Resource Citations](resource_citations.md)。
