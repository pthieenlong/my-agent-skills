---
name: website-ui-copy
description: Choose, write, or review natural, context-appropriate interface wording for websites and web apps, including CMS and admin dashboards. Use when designing or implementing UI text, labels, actions, status messages, forms, empty states, and errors, or when writing the response shown after an action (toasts, result dialogs, bulk or sync results, user-facing API messages) in Vietnamese or English; also use when reviewing existing interface copy. Respect the product's language, audience, and established terminology. Do not use for marketing campaigns or general technical documentation.
---

# Website UI copy

Write interface text that helps the actual user understand the current situation and take the intended action. Apply this skill while drafting, building, or reviewing a website interface, including text embedded in code and accessibility labels.

## Understand the context

- Read the request, product instructions, design system, existing nearby screens and terminology before choosing words. Identify the audience, language, task, and what each action really does. Existing product-specific guidance and the user's instructions take precedence over these defaults.
- Match the established language and register; do not assume every website is Vietnamese. For a Vietnamese CMS, default to natural, concise Vietnamese for the staff using it, without forced pronouns or a marketing tone.
- Preserve established business terms and meaningful distinctions. Do not invent business rules, consequences, states, permissions, or promises to make a sentence sound complete. If a distinction affects the meaning and cannot be established, ask or flag it instead of guessing.

## Choose the words

- Name things as users know them, not after implementation details, API fields, internal jargon, or literal English translations. Keep familiar domain terms or English where the audience actually uses them; do not translate product names or identifiers.
- Make labels specific and consistent across navigation, headings, forms, buttons, and messages. Use a noun for an object or field and an action verb for a button; distinguish actions such as lưu, xuất bản, ẩn and xóa only when they reflect the real behavior.
- Keep wording short but explicit enough to understand without guessing. Avoid filler, sales language, exaggerated claims, robotic phrasing, unnecessary punctuation, and decorative emoji. Do not shorten away important context.
- Write form labels independently of placeholders; use helper text for necessary format or constraints only when known. Say which field needs attention and how to correct it when the cause is known.
- For empty states, say what is absent and suggest a relevant next action only if available. For errors, state what happened and a useful next step when known; do not blame the user, expose technical details, or claim a cause that has not been confirmed. For success, describe the completed action, not one that is still pending.
- For consequential actions, make the button and confirmation identify the actual action and object; mention irreversible effects only when established. Do not imply deletion, publication, notifications, or other effects without evidence.
- Accessible names should describe the control's purpose and match visible text where applicable. Check text in context for ambiguity, truncation and consistency; do not rely on color, icons, or placeholders alone to convey meaning.

## Write response messages

Before writing or reviewing text that reports the result of an action, read [references/response-messages.md](references/response-messages.md). Establish from the code what actually happened in each system, then lead with that result, followed by the reason and next step when known. Never report success for an action that was blocked, is still running, or has an unknown result, even if the requested wording says so.

## Quick examples (adapt to actual behavior)

- Vague “Xử lý” → “Duyệt yêu cầu” when the action really approves a request.
- Technical “Fetch data failed” → “Không tải được danh sách. Vui lòng thử lại.” when retry is available.
- Generic “Không có dữ liệu” → “Chưa có đơn hàng” when the list is known to be empty.
- Ambiguous “OK” → “Xóa bài viết” when confirming that specific deletion.

Before finishing, read the changed text as the intended user: can they tell what it refers to, what happens next, and what to do? Check nearby copy and existing tests or stories affected by wording changes; do not change behavior merely to fit the copy.
