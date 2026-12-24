# Response messages

Use for text shown after an action: toasts, result dialogs, inline errors, and API messages that reach the user. Covers Vietnamese and English.

## 1. Establish the facts first

Read the handler, service, and error branches that produce the message, not only the current string. Find out:

- **Action and object:** what the user asked for, on which record, and how many.
- **Actual result in each system:** what changed, what did not, and what is still running, both here and in any external system.
- **Reason:** the confirmed cause, in terms the user knows.
- **Next step:** what this user can really do, given their permissions and the available screens.
- **Reader and surface:** staff or customer; toast, dialog, or inline; the languages the product supports.

If a missing fact would change the meaning, ask. When nobody can answer, write only what is confirmed and list the open question. Never fill the gap with a plausible cause or fix.

A requested or existing wording can contradict the code. Follow the facts and point out the mismatch: "Xoá thành công, chưa xoá trên MISA" is wrong if the deletion was blocked and nothing was removed.

## 2. Identify the outcome

| Outcome | What the message must make clear |
|---|---|
| Success | The completed action and its object |
| Partial, across records | How many succeeded, which did not, and why |
| Partial, across systems | What changed here and what remains in the other system |
| Blocked by a rule | Nothing changed, the rule, and how to proceed if known |
| Failed | What did not happen, and whether retrying is useful |
| In progress | The request was accepted but is not finished |
| Unknown, such as a timeout | The result is unconfirmed; check before repeating an action that could run twice |

Do not merge blocked with failed, or unknown with failed: the user has to act differently.

## 3. Write the message

- Lead with the result, then the reason, then the next step. Leave out any part that is unknown or adds nothing.
- For one record, name it and drop the count: not "0/1 đơn". For several, give the count and list only the records that need attention. Group records that share a reason.
- Do not repeat the same fact in the title and body. Use a specific title ("Chưa xoá được đơn"), not the name of the process ("Kết quả xử lý hàng loạt").
- Translate internal reasoning into its effect on the user. "Đơn mồ côi", "orphan record", "sync conflict", and status codes belong in logs. Keep product names and record codes unchanged.
- Say only what the user needs in order to understand or act; do not explain why the system was designed that way.
- Match visual severity to the outcome: do not show a success style when nothing succeeded.
- Do not expose stack traces, queries, internal paths, or other people's data.

### Vietnamese

- Use "Đã + động từ" for completed work and "Chưa ... được" or "Không ... được" for work that did not happen. "Chưa" suggests it may still be possible; "không" is neutral or final.
- Prefer "Đã xoá đơn" to "Xoá đơn thành công" or "Đơn đã được xoá thành công", unless the product already uses that pattern consistently.
- Omit pronouns when the sentence is clear. Use "Vui lòng" only when asking for something, at most once.
- Follow the product's existing spelling, such as "xoá" or "xóa", and put a space after a colon.

### English

- Use sentence case and plain verbs: "Order deleted", "Couldn't delete order". Avoid "successfully", "Oops", and "An error has occurred" when the actual result is known.
- Handle singular and plural through the project's i18n mechanism; do not write "order(s)".

### Both languages

Write each language from the same facts, not word by word from the other. Meaning, certainty, and next step must match; sentence structure need not. Keep variables identical in both, use named placeholders, and avoid assembling sentences from translated fragments.

## 4. Deliver the set

Cover the outcomes the code can actually return, not every row in the table above. When proposing copy, give for each: the outcome or condition, the text in each supported language, and its variables. When implementing, put the strings where the project already keeps them.

If the API returns only a raw sentence, or too little to tell outcomes apart, say what is missing, such as a reason code or per-record results. Do not change the API contract unless that is part of the task.

## Examples

These depend on the stated facts. Do not reuse one because the action looks similar.

**One order, blocked because it is already in MISA; nothing was deleted**

- Before: "Đã xoá 0/1 đơn. Không xử lý 1 đơn: ESO-11/26-3372:đơn đã có trên MISA, xoá ở đây sẽ để lại đơn mồ côi bên MISA"
- vi: "Chưa xoá được đơn {orderCode} vì đơn đã có trên MISA."
- en: "Couldn't delete order {orderCode} because it's already in MISA."
- Only if deleting it in MISA first is confirmed to unblock it, add: "Hãy xoá đơn trên MISA trước, rồi thử lại." / "Delete it in MISA first, then try again."

**Deleted here, still in MISA**

- vi: "Đã xoá đơn {orderCode}. Đơn vẫn còn trên MISA."
- en: "Order {orderCode} was deleted here but is still in MISA."

**Five orders selected, one blocked**

- vi: "Đã xoá 4/5 đơn. Chưa xoá được {orderCode} vì đơn đã có trên MISA."
- en: "Deleted 4 of 5 orders. {orderCode} wasn't deleted because it's already in MISA."

**Sync queued, not finished**

- Before: "Đồng bộ thành công"
- vi: "Đang đồng bộ đơn {orderCode} sang MISA."
- en: "Syncing order {orderCode} to MISA."

**Timeout while creating an invoice; the result is unknown**

- Before: "Tạo hoá đơn thất bại. Vui lòng thử lại."
- vi: "Chưa xác nhận được hoá đơn đã tạo hay chưa. Hãy kiểm tra danh sách hoá đơn trước khi tạo lại."
- en: "We couldn't confirm whether the invoice was created. Check the invoice list before trying again."
