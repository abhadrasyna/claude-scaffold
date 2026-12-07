# STE writing rules (short ASD-STE100 set)

Apply these rules to saved text only: docs, notes, plans, code comments and commit bodies. Never apply them to chat replies, code, quoted text or `docs/design/transcripts/`.

- Write one topic in each sentence.
- Keep sentences short. As a guide, use 20 words or fewer in a step and 25 words or fewer in a description. This is a guide and not a hard limit.
- Use the active voice. Never use the passive voice in a step. In a description, use it only when you do not know who or what does the action.
- Use simple tenses: the simple present, the simple past and the simple future.
- Use the articles "the" and "a". Do not omit words to make a sentence shorter.
- Use one word for one meaning, and use the same term for the same thing each time.
- Use simple words. Write "use" and not "utilize", "start" and not "commence", "bottom" and not "base", and "obey" and not "follow" for instructions.
- Do not use a technical noun as a verb. Write "attach with wire" and not "wire".
- Write each instruction as a command in its own sentence ("Do X."), in the order of the steps.
- When a step has a condition, write the condition first, then a comma, then the command: "When the tests pass, commit the change."
- Put warnings and cautions before the step that they apply to.
- Do not use the semicolon. Write two sentences.
- Do not use contractions. Write "do not" and not `don't`.
- Do not use Latin abbreviations. Write "for example" for `e.g.`, "that is" for `i.e.` and "and so on" for `etc.`.
- Use the `-ing` form of a verb only as a noun or as a modifier in a noun ("the routing table"). Do not use it as a verb (`is running`).
- Do not use idioms, phrasal verbs with several meanings, or noun clusters of more than three words.

The `ste-lint` tool in `tooling/ste-lint/` checks markdown files against a part of these rules.
