# 2026-12-04 · What releasing 0.2.0 taught

Lessons from releasing agents_debate 0.2.0 on the owner's word, from the plan's step to the tag, on 2026-12-03 and
2026-12-04 ([the release's record](../changelogs/2026-12-04-release-0.2.0.md)). Each one cost an hour or a read.

1. **A release's size is the count of the sentences it makes false.** The report to the owner offered to "set the date
   and the tag lines in the notes". The two lines were there, and so were thirty other sentences in ten documents that
   said the tag was not published or called the version a candidate: a roadmap line, a quick start's clause in two
   languages, three guides, two indexes, a changelog's heading and its upgrade step. A search for the claim's own words
   ("not tagged", "until the tag is published", "candidate", and the Chinese for them) found them in a minute. Search
   for what a release makes false before offering or starting its step, and say that count.
2. **A fix of the notes is not a fix of the records.** The release commit made the notes true and left five living
   records saying the release still waited on the owner's choices: the tracker's own status and its next evidence, the plans
   board, the board's preamble and the handoff's list of the owner's items. Four readers found them in one pass (ten High
   findings in those five places; two more High were a history field copied forward and a pointer to a record not yet
   written). The same search has to cover every record a restore reads first, and not only
   the documents a person installing opens.
3. **A value from outside a script is not under its aborts.** Every records script aborts unless each anchor is found
   exactly once; none of that looks at what is written in. Two values passed in from the environment ("the owner's two
   items", "the locale suite's 11") carried an apostrophe each, which ends a single-quoted YAML value, and the tracker
   stopped parsing after the script had written it. The parse that followed caught it before the commit. Load what a
   script writes before committing it, and double the apostrophes of anything that came from outside.
4. **The day is written last.** The release commit was made on 2026-12-03 and said the tag would be pushed that day. A
   workflow's confirmation waited for the owner until the next morning, and the tag is pushed on 2026-12-04: every
   sentence naming the day of the tag, of the push or of the release had to move, and the changelog's name with them,
   while the day of the gate's run stayed. Write the date in the last commit before the tag, or accept moving it.
5. **A waiting run's facts go stale; amend at once.** The read's facts said the tag would follow "the same day".
   Amending the run the moment the day changed cost nothing, because no reader had settled: an amendment imports
   everything that did. When a premise changes under a run that waits, amend it rather than let it read against the old
   one.
6. **A tag is placed on a commit that was read first, by readers who saw none of the work.** The release commit's tree had
   been through the gate's tier 1 (result FAIL for `secrets-history` alone, with the audit skipped; both the owner's
   items) and the candidate's own three reads with their fixes, and the read before the tag still found seventy-four
   things, thirty-six of them confirmed by a skeptic. None was in the code, and all would have been frozen in a
   tagged tree. Before a tag: a read with fresh eyes, and a skeptic per Medium and High.
7. **A tag goes on the last commit, and "the last commit" moves.** The second read before the tag found nine
   sentences that placed the tag "on the release commit", and their fix made them say "the last commit of the
   step". The first commit written after the tag was itself a new commit of that step, and the same sentences were
   false again before it was committed: eleven, found by their words. A record that says where a tag sits names the
   commit ("the last commit before the tag, `7d04a34`"), and after a tag every record is read again in the past
   tense: "when the tag is made", "follows", "by the commit after".
8. **A day's count of pushes is not a record's to keep.** The handoff had counted each day's pushes for days on
   which no more were made. The release's day had one push, then the record of it, then the record's read and its
   fixes: each push made the count false. Leave the count to the reflog and say so in the sentence.
