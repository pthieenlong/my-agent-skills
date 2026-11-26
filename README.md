# agent-skills

Bộ skill cá nhân, dùng chung cho Claude Code, Codex và Antigravity (agy).

Mỗi skill là một thư mục có `SKILL.md` (frontmatter `name`, `description`). `agents/openai.yaml` là metadata hiển thị trên Codex, không bắt buộc.

## Cài một skill

Repo này là nguồn duy nhất; các agent đọc qua symlink:

```sh
name=website-ui-copy
ln -s "$PWD/$name" ~/.agents/skills/$name               # Codex + Antigravity
ln -s ../../.agents/skills/$name ~/.claude/skills/$name # Claude Code
```

Sửa skill trong repo là các agent thấy ngay, không cần copy lại. Mở phiên mới của agent để nạp skill vừa thêm.

Không copy skill vào `~/.codex/skills`: Codex đã đọc `~/.agents/skills`, copy thêm sẽ ra hai bản trùng tên.
