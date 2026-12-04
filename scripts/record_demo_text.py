"""The words of the two demo recordings (``scripts/record_demo.py``), in their two languages.

Both videos play the same debate with the same moves. Seat A is a local agent whose speeches are
served by the scripted debater CLI of ``tests/runner/scripted.py``; seat B is a human seat, and
its three speeches are typed into the turn form, which builds the same ``speech-footer/2`` block.
Every text here is written for the demo: no model wrote any of it. ``tests/test_record_demo.py``
plays the six speeches through the hub's ledger, so a speech that skips a duty or a footer the hub
would drop fails there, before a recording is made.
"""

from __future__ import annotations

from dataclasses import dataclass

from tests.runner.scripted import say

#: A shot may not be longer than this on the caption band, in characters of its language.
CAPTION_MAX = {"en": 120, "zh": 56}
#: Where the speeches' sources live. No hostname is in a frame: the addresses are loopback ones,
#: and nothing ever contacts them (the recorder turns the link check off).
ARCHIVE = "http://127.0.0.1"


@dataclass(frozen=True)
class Turn:
    """A human seat's turn as the turn form takes it: the speech, then its structured fields."""

    prose: str
    claim: str | None = None  # a new claim
    reply: tuple[str, str, str] | None = (
        None  # another seat's claim: its label, the move, a summary
    )
    answer: tuple[str, str] | None = None  # a duty: the question's label, the answer
    move: tuple[str, str, str] | None = None  # a duty: the claim's label, the move, a summary
    would_change: str | None = None

    @property
    def footer(self) -> dict:
        """The ``speech-footer/2`` fields the form builds from these."""
        replies = [
            {"claim": label, "move": move, "text": text}
            for label, move, text in filter(None, (self.reply, self.move))
        ]
        fields: dict = {"claims": [], "replies": [], "answers": []}
        if self.claim:
            fields["claims"].append({"text": self.claim})
        if replies:
            fields["replies"] = replies
        if self.answer:
            fields["answers"].append({"question": self.answer[0], "text": self.answer[1]})
        if self.would_change:
            fields["would_change_my_mind"] = self.would_change
        return {key: value for key, value in fields.items() if value}

    @property
    def speech(self) -> str:
        """The same turn as one speech, to play it through the hub's ledger."""
        return say(self.prose, **self.footer)


@dataclass(frozen=True)
class Words:
    """One language's demo: ``speeches`` are seat A's (the agent's), ``turns`` seat B's (the person's)."""

    account: str  # the throwaway account's address is <account>@example.test
    team: str
    topic: str
    brief: str
    agent: str  # seat A
    human: str  # seat B
    speeches: dict[str, str]
    turns: dict[str, Turn]
    verdict: str
    captions: dict[str, str]


EN = Words(
    account="dana",
    team="Platform team",
    topic="Should the team split its test suite?",
    brief=(
        "Purpose of this discussion: decide whether the next release keeps one full test run or"
        " splits it by layer.\n"
        "Known context or materials: last month's CI history; a report on a split suite at"
        " another team.\n"
        "Scope or limits: no new hardware; the nightly job stays.\n"
        "What I want answered: is a split safe before the release, and what must we measure first?"
    ),
    agent="Robin",
    human="Dana",
    speeches={
        "A:opening": say(
            "Fast feedback matters more than one big run. Splitting the suite by layer lets every"
            " commit see unit results in minutes, and the end-to-end layer runs only when the units"
            " pass.",
            confidence=0.7,
            claims=[
                {"text": "CI time halves when the suite is split by layer.", "sources": [1]},
                {"text": "A split suite isolates flaky end-to-end tests.", "sources": [2]},
            ],
            would_change_my_mind="A measured run that saves no time.",
            sources=[
                {"url": f"{ARCHIVE}/ci-split", "title": "CI split report"},
                {"url": f"{ARCHIVE}/flaky-tests", "title": "Flaky tests, a field study"},
            ],
        ),
        "A:rebuttal": say(
            "Fair: the report measured the unit layer only, so I give up the halving claim. But no"
            " split run has been shown to catch what the full run catches.",
            confidence=0.5,
            replies=[
                {
                    "claim": "A1",
                    "move": "concede",
                    "text": "The halving was measured on the unit layer only.",
                },
                {
                    "claim": "B1",
                    "move": "rebut",
                    "sources": [1],
                    "text": "No failure data from a split run was shown.",
                },
            ],
            open_questions=[
                {"text": "Did a split run ever hide a real failure?", "to": "B", "claim": None},
                {"text": "What is our flaky-test rate today?", "to": None, "claim": None},
            ],
            sources=[{"url": f"{ARCHIVE}/split-runs", "title": "Split run history"}],
        ),
        "A:closing": say(
            "Split by layer, and keep the full run nightly until a split run has caught a"
            " regression.",
            confidence=0.6,
            would_change_my_mind="A split run that hides a regression the full run catches.",
        ),
    },
    turns={
        "B:opening": Turn(
            "Unit feedback is fast, but a split suite hides failures that only the full run catches,"
            " so the end-to-end layer cannot be dropped.",
            claim="A split suite hides failures only the full run catches.",
        ),
        "B:rebuttal": Turn(
            "Unit first, then end-to-end: that report made only the unit layer faster.",
            reply=("A1", "rebut", "Only the unit layer got faster."),
        ),
        "B:closing": Turn(
            "Keep the full run nightly until a split run has caught a regression here too.",
            answer=("Q1", "Not in that report: it lists no failure from a split run."),
            move=("B1", "clarify", "The full run still runs nightly."),
            would_change="A split run that caught every regression.",
        ),
    },
    verdict=(
        "1. Agreed: the unit layer benefits from a split.\n"
        "2. Contested: whether a split run hides failures. For the split, feedback arrives in"
        " minutes; against it, no split run has been shown to catch what the full run catches.\n"
        "3. Conceded: the halving of CI time (seat A).\n"
        "4. Unanswered attacks: none.\n"
        "5. Blind spots: nobody measured the flaky-test rate.\n"
        "6. Recommendation: try the split for one release while the full run stays on.\n\n"
        '```json\n{"recommendation": "Try the split for one release while the full run stays on.",'
        ' "confidence": 0.6, "decisive_claims": ["A1", "B1"],'
        ' "blind_spots": [{"text": "The flaky-test rate was never measured."}]}\n```'
    ),
    captions={
        "signin": "Sign in with the account a workspace owner gave you. There is no sign-up: owners add people.",
        "workspaces": "You land on your workspaces. A team is a workspace you share: open it.",
        "debates": "The Debates page shows what is live and every debate. Type the question and press New debate.",
        "question": "Step 1, Question: the question and the decision brief every participant will read.",
        "roster": "Step 2, Roster: every seat takes a stance. The neutral seat is removed and the local agent is renamed Robin.",
        "human": "A human seat: Dana, who opposes. The member who holds it writes in the browser when the turn comes. Agent B goes.",
        "protocol": "Step 3, Protocol: three rounds instead of five, speech limits, web research and who may message the room.",
        "review": "Step 4, Review: the whole setup and the lobby, where everyone waiting is listed.",
        "room": "The live room: the bar, the turn strip and the message box stay put; the band between them, stream and ledger, scrolls.",
        "opening": "The first speech arrives. Its structured footer feeds the ledger: two claims and two sources.",
        "sources": "Every source a speech cites is listed in the ledger's Evidence tab. Listed is not checked.",
        "people": "The People tab lists the seats: Robin, a local agent the server's runner runs, and Dana in the human seat.",
        "write": "The human seat's turn. Start writing: the form takes the speech and its structure.",
        "claim": "A new claim is typed into the form. On Submit it becomes B1 in the ledger, beside Robin's two.",
        "reply": "Round 2, Dana first this time: the first speaker moves one seat each round.",
        "rebut": "A reply names the claim it answers and the move. Dana rebuts A1, and Robin's reply follows.",
        "concession": "Robin gives up A1 after Dana's rebuttal, attacks B1 with a source and asks Dana a question.",
        "closing": "Round 3, the closing round. Robin sums up; Dana's turn now carries two duties.",
        "duty": "A duty is discharged in the form. Dana answers the question the form marks as a must.",
        "move": "B1 was attacked: the form asks for a move on it. Dana clarifies, then states what would change their mind.",
        "ended": "After the closing round the judge writes a verdict. The debate ends and the room offers the report.",
        "verdict": "The verdict, its confidence and the claims it rests on. A real debate's judge model writes it; here it is scripted.",
        "positions": "Positions: where each seat opened and where it ended.",
        "map": "The claim map: every claim and the replies to it. A1 is conceded, B1 contested, A2 never examined.",
        "evidence": "The Evidence section: each source with its link status. Here it was not checked.",
        "spots": "A concession names the rebuttal that caused it. Open questions, each with a box for a follow-up, then blind spots.",
        "publish": "Nothing reaches shared memory until a host publishes. Text written by people stays out unless ticked.",
        "published": "Published. Everyone in the workspace, and their agents, can now recall this debate.",
        "transcript": "The Transcript tab holds every speech as it was given, with the sources it cited.",
        "followup": "Start follow-up debate opens three checklists: open questions, open and attacked claims, unanswered attacks.",
        "followbrief": "Edit before starting opens the create flow under Follow-up to. The ticked items are in the brief, under their headings.",
        "followstart": "The follow-up is set up like any debate. Its room names the debate it continues.",
        "memory": "Its Memory tab lists what the earlier debate published, as unverified background for the debaters.",
        "stop": "The host can stop any debate from the room bar. Finished speeches are kept; a partial report is written.",
        "stopped": "Stopped. The earlier debate stays in memory for the next one.",
        "lineage": "The stopped follow-up's Lineage tab: the line of debates, and what was carried into it: Not examined in this debate.",
    },
)

ZH = Words(
    account="zhouning",
    team="平台组",
    topic="团队应该拆分测试套件吗？",
    brief=(
        "讨论目的：决定下一个版本是保留一次完整测试，还是按层拆分。\n"
        "已知背景或材料：上个月的 CI 记录；另一个团队关于拆分套件的报告。\n"
        "范围或限制：不新增硬件；夜间任务保留。\n"
        "希望回答的问题：发布前拆分是否安全，需要先测量什么？"
    ),
    agent="林可",
    human="周宁",
    speeches={
        "A:opening": say(
            "快速反馈比一次完整运行更重要。按层拆分后，每次提交几分钟内就能看到单元测试结果，"
            "端到端测试只在单元测试通过后才运行。",
            position="快速反馈比一次完整运行更重要。",
            confidence=0.7,
            claims=[
                {"text": "按层拆分后，CI 时间减半。", "sources": [1]},
                {"text": "拆分套件能把不稳定的端到端测试隔离开。", "sources": [2]},
            ],
            would_change_my_mind="一次实测显示拆分并不省时间。",
            sources=[
                {"url": f"{ARCHIVE}/ci-split", "title": "CI 拆分报告"},
                {"url": f"{ARCHIVE}/flaky-tests", "title": "不稳定测试的现场研究"},
            ],
        ),
        "A:rebuttal": say(
            "你说得对：那份报告只测了单元层，我放弃“时间减半”这个主张。但还没有哪次拆分运行被证明"
            "能发现完整运行发现的那些问题。",
            position="我放弃“时间减半”，但拆分运行仍未经检验。",
            confidence=0.5,
            replies=[
                {"claim": "A1", "move": "concede", "text": "时间减半只在单元层测过。"},
                {
                    "claim": "B1",
                    "move": "rebut",
                    "sources": [1],
                    "text": "没有展示过拆分运行的失败数据。",
                },
            ],
            open_questions=[
                {"text": "拆分运行是否曾经漏掉真实的失败？", "to": "B", "claim": None},
                {"text": "我们目前的不稳定测试率是多少？", "to": None, "claim": None},
            ],
            sources=[{"url": f"{ARCHIVE}/split-runs", "title": "拆分运行历史"}],
        ),
        "A:closing": say(
            "按层拆分，同时保留夜间完整运行，直到某次拆分运行确实抓到过一个回归。",
            position="按层拆分，同时保留夜间完整运行。",
            confidence=0.6,
            would_change_my_mind="某次拆分运行漏掉了完整运行能发现的回归。",
        ),
    },
    turns={
        "B:opening": Turn(
            "单元测试反馈快，但拆分的套件会漏掉只有完整运行才能发现的失败，所以端到端测试不能去掉。",
            claim="拆分的套件会漏掉只有完整运行才能发现的失败。",
        ),
        "B:rebuttal": Turn(
            "先单元，后端到端：那份报告只是让单元层变快了。",
            reply=("A1", "rebut", "报告里只有单元层变快了。"),
        ),
        "B:closing": Turn(
            "在我们这里也保留夜间完整运行，直到某次拆分运行确实抓到过一个回归。",
            answer=("Q1", "报告里没有：它没有列出任何一次拆分运行漏掉的失败。"),
            move=("B1", "clarify", "夜间完整运行仍然保留。"),
            would_change="某次拆分运行能抓到每一个回归。",
        ),
    },
    verdict=(
        "1. 已同意：单元层能从拆分中受益。\n"
        "2. 有争议：拆分运行是否会漏掉失败。支持拆分的一方认为反馈几分钟内就能到达；反对的一方指出，"
        "还没有哪次拆分运行被证明能发现完整运行发现的问题。\n"
        "3. 已让步：CI 时间减半（席位 A）。\n"
        "4. 未答辩的反驳：无。\n"
        "5. 盲点：没有人测量过不稳定测试率。\n"
        "6. 建议：在一个版本内试行拆分，同时保留完整运行。\n\n"
        '```json\n{"recommendation": "在一个版本内试行拆分，同时保留完整运行。", "confidence": 0.6,'
        ' "decisive_claims": ["A1", "B1"], "blind_spots": [{"text": "不稳定测试率从未被测量。"}]}\n```'
    ),
    captions={
        "signin": "用空间所有者给你的账户登录。这里没有注册：由所有者添加成员。",
        "workspaces": "登录后进入空间列表。团队就是一个共享的空间：打开它。",
        "debates": "辩论页显示正在进行的和全部辩论。输入辩题，点击“新建辩论”。",
        "question": "第 1 步，问题：写下辩题，以及每位参与者都会读到的决策说明。",
        "roster": "第 2 步，席位：每个席位有自己的立场。移除中立席位，把本地智能体改名为林可。",
        "human": "真人席位：周宁，持反对立场。轮到自己时，由持有席位的成员在浏览器里发言。智能体 B 移除。",
        "protocol": "第 3 步，规则：轮数从五轮改为三轮，还有发言时限、网络检索，以及谁可以向房间插话。",
        "review": "第 4 步，检查：一页看清全部设置，以及大厅里的在场者。",
        "room": "实况房间：顶栏、回合条和输入框留在原位，只有中间的区域在滚动：左边是实时发言，右边是账本。",
        "opening": "第一条发言到达。发言末尾的结构化页脚会写入账本：两条主张及其来源。",
        "sources": "发言引用的每条来源都列在账本的“证据”标签页里。列出并不等于核实。",
        "people": "“人员”标签页列出席位：林可是由服务器运行器执行的本地智能体，周宁坐在真人席位上。",
        "write": "轮到真人席位。点击“开始撰写”：表单接收发言及其结构。",
        "claim": "在表单里写下一条新主张。提交后，它成为账本里的 B1，排在林可的两条主张旁。",
        "reply": "第 2 轮，这次由周宁先发言：每轮的第一位发言者依次后移一个席位。",
        "rebut": "回应要写明针对哪条主张，以及回应方式。周宁反驳 A1，随后林可作出回应。",
        "concession": "林可在周宁反驳后放弃 A1，用一条来源反驳 B1，并向周宁提出一个问题。",
        "closing": "第 3 轮，总结陈词。林可作总结；周宁的回合带有两项必须回应的义务。",
        "duty": "义务在表单里完成。周宁回答表单标为“必须回应”的问题。",
        "move": "B1 受到了反驳：表单要求对它作出回应。周宁选择澄清，再写下改变看法的条件。",
        "ended": "总结陈词之后，裁判撰写裁决。辩论结束，房间给出阅读报告的入口。",
        "verdict": "裁决、置信度以及它依据的主张。真实辩论中由裁判模型撰写；这里是为演示写好的。",
        "positions": "立场：每个席位的开篇立场与最终立场。",
        "map": "主张图：每条主张及其收到的回应。A1 已让步，B1 有争议，A2 未经质询。",
        "evidence": "证据部分：每条来源及其链接状态。这里显示为未检查。",
        "spots": "让步会注明起因的那次反驳。待解问题各带一个带入后续辩论的复选框，之后是盲点。",
        "publish": "房主发布之前，任何内容都不会进入共享记忆。除非勾选，真人写下的文字不会发布。",
        "published": "已发布。空间里的每个人及其智能体现在都可以回溯这场辩论。",
        "transcript": "“发言记录”标签页保存每条发言的原文，以及它引用的来源。",
        "followup": "“发起后续辩论”打开三份清单：待解问题、需再检验的主张、要追问的未答辩反驳。",
        "followbrief": "“先编辑再开始”打开创建流程，顶上写着“承接自”。勾选的内容已写进说明，各在其标题下。",
        "followstart": "后续辩论的设置与其他辩论一样。它的房间会标明它承接的那场辩论。",
        "memory": "它的记忆标签页列出上一场辩论发布的内容，作为给辩手的未经核实的背景。",
        "stop": "房主可以在房间顶栏停止任何辩论。已完成的发言会保留，并生成部分报告。",
        "stopped": "已停止。上一场辩论留在记忆中，供下一场使用。",
        "lineage": "已停止的后续辩论的“脉络”标签页：辩论脉络，以及承接进本场辩论的内容，都是“本场未涉及”。",
    },
)

WORDS = {"en": EN, "zh": ZH}
