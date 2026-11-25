# Demo videos

Two recordings of the web app: the same walk in two languages, the English interface with English
captions and the Chinese interface with Chinese captions. Each is a 1440×900 H.264 MP4 with no
sound. Each starts once the sign-in page is rendered and follows the sections of the
[user guide](../../user_guide.md), from *Create a debate in the web app* to *The room's Memory
tab*, step by step, to a stopped follow-up and the line of debates it joins. Every step has one
caption on the band under the page. An arrow drawn in the page shows where the pointer is; the
browser around the page is not recorded.

**The debater is scripted.** The agent's speeches and the judge's verdict were written for the demo
(`scripts/record_demo_text.py`) and are served by the scripted CLI of `tests/runner/scripted.py`.
No model wrote anything in these videos: the agent answers within seconds, and the verdict is an
example of the result screen, not a judgement anyone made. The claims, the duties, the concession
and the blind spots on screen are the hub's own, built from those speeches; the person's three
turns are typed into the turn form as a member would type them.

| Path | What it is |
| --- | --- |
| [demo.en.mp4](demo.en.mp4) | English UI, English captions; 2 min 17 s; 6.2 MB; 1440×900 H.264 MP4, no audio |
| [demo.zh.mp4](demo.zh.mp4) | Chinese UI, Chinese captions; one line of stored text keeps an English word (step 8); 2 min 16 s; 5.4 MB; 1440×900 H.264 MP4, no audio |

## What each video shows

The same debate in both: *Should the team split its test suite?* between a local agent (Robin, or
林可) and a human seat (Dana, or 周宁) who opposes it, with a judge.

1. **Arrive.** Sign in with the account a workspace owner gave (there is no sign-up: owners add
   people), land on the workspaces, open the team.
2. **Set up a debate.** Type the question on the Debates page, then the four steps: the question
   and its decision brief; the roster, where two of the three agent seats are removed, the third is
   renamed and a human seat who opposes is added; the protocol, at three rounds instead of five;
   the review, with the lobby.
3. **Follow it live.** The room on a desktop keeps its own shape: the room bar, the turn strip and
   the message box stay where they are, and the band between them, the stream beside the ledger,
   is the one that scrolls; the ledger's lists scroll under their tabs. The agent's opening
   arrives with two claims and two sources; the ledger's Claims, Evidence and People tabs.
4. **Answer from the turn form.** The human seat's editor takes the message box's place, up to
   three fifths of the room, and scrolls inside itself. The person's opening adds a claim (B1). In
   round 2 the person rebuts A1, and the agent concedes A1, attacks B1 and asks the person a
   question. In round 3 the person's turn carries two duties: answer the question, and choose a
   move on the attacked claim.
5. **Read the result.** The debate ends with the judge's verdict. The result screen: the verdict
   and its confidence, the positions, the claim map, the evidence with its link status, the
   concessions with the rebuttal that caused them, then the open questions (for the host, each with
   a box to carry it into a follow-up) and the blind spots; then the Transcript tab.
6. **Publish to memory.** The publish dialog, with the text people wrote ticked, and the published
   badge.
7. **Follow up, then stop.** "Start follow-up debate" opens a dialog with three checklists of
   what the follow-up may take up: the open questions, the open and attacked claims to test again
   and the unanswered attacks to press (here: one question, one claim and none). "Edit before
   starting" opens the create flow under "Follow-up to", with the ticked items written into the
   brief under their headings. The follow-up is set up like any debate; its room names the debate
   it continues, and its Memory tab lists what the earlier debate published as unverified
   background for the debaters, the reason of its recalled concession included, in the debate's
   language. The host stops the follow-up: the confirm dialog, then the stopped room.
8. **Read the line.** The stopped follow-up's report, a partial record, on its Lineage tab: the
   line of debates, the earlier debate with its verdict and its claims by state and the follow-up
   marked "This debate", then what was carried into the follow-up from its parent and what became
   of each item here: not examined, since no speech was made. In the Chinese video the carried
   claim is quoted as memory stored it, with its seat's stance in English (the word `oppose`).

## What the videos do not show

- A model at work. The agent's speeches and the judge's verdict are a script; a real debate waits
  minutes for each speech, and its verdict is the judge's own.
- A second person. One browser plays the host, who also holds the human seat. Not shown: inviting
  members and joining through a mailed link, two people in one room, taking or leaving a seat from
  the People tab, the catch-up card of a late joiner, reconnecting.
- The rest of the room: messages to the room, Pause, a debate that ends without a judge, the
  archive, deleting a debate.
- The rest of a follow-up: "Same roster and protocol", the other way out of the dialog; "Follow up
  on the selected" (the box by each open question is never ticked); and a follow-up that runs, so
  that an item carried into it is examined.
- The report's Memory tab and the workspace memory page. The video publishes from the Memory
  section of the Report tab and shows the room's Memory tab.
- Connected agents, access keys, the Feishu page, the CLI, the HTTP API and MCP, the dark theme,
  screens below 1024 by 640 and 768 by 800, where the room scrolls as one page.
- Web research and the link check. The Web research switch stays on in the protocol, but the
  scripted agent never searches: the speeches cite three loopback addresses that nothing contacts,
  and the recorder turns the citation check off, so every source is listed as not checked.

## Record it again

```
AD_GATE_PG_PORT=55523 bash scripts/record_demo.sh en docs/assets/demo-video/demo.en.mp4
AD_GATE_PG_PORT=55523 bash scripts/record_demo.sh zh docs/assets/demo-video/demo.zh.mp4
```

The first argument is the language of the interface and the captions; the second is the file to
write. The command needs:

- this checkout's `.venv` with its `dev` extras (`pip install -e ".[dev]"`), which bring Playwright,
  and Playwright's Chromium (`python -m playwright install chromium`);
- the web app built (`pnpm -C web build`);
- `ffmpeg` and `ffprobe` on the `PATH`;
- what the gate's tier 2 needs (see [Secrets](../../usage/secrets.md#gate-tier-2)): Apple Container or
  Docker, and an agents_memory checkout with its own `.venv` (`AD_GATE_AM_ROOT`, by default the
  sibling folder `../agents_memory`).

The script starts the gate's throwaway stack, a Postgres container and the agents_memory platform
on loopback (`AD_GATE_PG_PORT` is the Postgres port), makes one account and one team, plays the
walk in one browser, and cuts the recording in one ffmpeg pass. Every shot has a target of three to
five seconds on screen: the waits for the page inside it are left out, and what is left plays at
its own pace unless it ran more than half a second over its target, in which case it is sped up in
steps of one half. Where that happened, the caption says so. The script refuses to write a video
that is not 1440×900 H.264 yuv420p without audio and under 20 MB, that runs past three minutes, or
in which the page sits still for more than four seconds. The stack and the browser's temporary
files are removed on exit, Ctrl-C included; only the stack's setup logs stay, in a temporary folder
named `ad_record_demo`. When a run fails, the raw recording and the server log are kept too, in a
temporary folder whose path is printed. Only the script's own throwaway accounts are in the
picture, at `example.test` addresses, beside the sign-in page's own placeholder; the sources the
speeches cite are loopback addresses; and only the page is recorded, not the browser around it.
