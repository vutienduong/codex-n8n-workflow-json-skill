# n8n-workflow-json-skill

Git repo chứa skill `n8n-workflow-json` cho Codex.

## Structure

```text
n8n-workflow-json/
```

Folder này là bản nên được Git track. Nên dùng repo này làm source of truth.

## Recommended Setup

```bash
ln -s /Users/duongvu/Documents/personal_projs/Codex-Mar-5-26/n8n-workflow-json-skill/n8n-workflow-json \
  /Users/duongvu/.codex/skills/n8n-workflow-json
```

Cách tốt nhất là:

1. Giữ repo này ở:
   `/Users/duongvu/Documents/personal_projs/Codex-Mar-5-26/n8n-workflow-json-skill`
2. Biến folder Codex skill ở:
   `/Users/duongvu/.codex/skills/n8n-workflow-json`
   thành symlink trỏ vào:
   `/Users/duongvu/Documents/personal_projs/Codex-Mar-5-26/n8n-workflow-json-skill/n8n-workflow-json`

Khi đó bạn chỉ cần sửa file trong repo Git, và Codex cũng sẽ đọc đúng các thay đổi đó qua symlink.

## Safe Migration

Nếu folder skill thật đã tồn tại trong `~/.codex/skills/`, backup trước rồi mới tạo symlink:

```bash
mv /Users/duongvu/.codex/skills/n8n-workflow-json \
  /Users/duongvu/.codex/skills/n8n-workflow-json.backup

ln -s /Users/duongvu/Documents/personal_projs/Codex-Mar-5-26/n8n-workflow-json-skill/n8n-workflow-json \
  /Users/duongvu/.codex/skills/n8n-workflow-json
```

Kiểm tra link:

```bash
ls -ld /Users/duongvu/.codex/skills/n8n-workflow-json
```

Nếu cần rollback:

```bash
rm /Users/duongvu/.codex/skills/n8n-workflow-json
mv /Users/duongvu/.codex/skills/n8n-workflow-json.backup \
  /Users/duongvu/.codex/skills/n8n-workflow-json
```

## Daily Workflow

```bash
cd /Users/duongvu/Documents/personal_projs/Codex-Mar-5-26/n8n-workflow-json-skill
git status
git add .
git commit -m "Update skill"
git push
```

Mọi thay đổi trong repo sẽ tự phản ánh sang đường dẫn skill mà Codex dùng.

## Alternative: Copy Instead Of Symlink

Nếu bạn không muốn dùng symlink, vẫn có thể copy/sync thủ công:

```bash
cp -R n8n-workflow-json /Users/duongvu/.codex/skills/
```

Nhưng cách này dễ bị lệch giữa bản Git và bản Codex đang dùng.

## Push To Your Git Remote

```bash
git remote add origin <your-git-url>
git push -u origin main
```
