# n8n-workflow-json-skill

Git repo chứa skill `n8n-workflow-json` cho Codex.

## What It Is

`n8n-workflow-json` là một skill giúp Codex làm việc tốt hơn với workflow export từ `n8n` dưới dạng file `.json`.

Skill này được thiết kế cho workflow rất thực tế:

1. Export workflow từ `n8n`
2. Đưa file JSON cho Codex sửa
3. Import lại vào `n8n`
4. Nếu lỗi, copy error hoặc execution log cho Codex
5. Codex cập nhật lại JSON thay vì đoán mò từ đầu

Nó không thay thế `n8n` editor. Nó giúp Codex hiểu file workflow như một graph có node, connection, expression ref, credential ref, rồi sửa an toàn hơn trong local loop này.

## Why It Is Useful

Khi chỉ làm việc qua file JSON, Codex rất dễ:

- đổi node name làm gãy expression
- sửa connections thiếu đồng bộ
- rename hoặc đổi id quá tay
- tập trung sai node khi bạn chỉ paste lỗi
- đề xuất thay đổi quá rộng dù bug chỉ nằm ở 1-2 node

Skill này thêm guardrail để tránh các lỗi đó.

## What It Does

Skill này giúp Codex:

- phân tích workflow JSON trước khi sửa
- đọc workflow như graph thay vì như text thuần
- phát hiện expression refs bị gãy
- diff workflow trước/sau theo ngữ nghĩa `n8n`
- triage error text hoặc execution JSON để đoán node đáng sửa nhất
- tự sinh edit plan kiểu `fix node X / inspect upstream Y / verify expression refs Z`

Nói ngắn gọn: nó làm cho vòng `export -> edit -> import -> debug -> repeat` đỡ mù và đỡ lệch hơn.

## When To Use It

Nên gọi skill này khi bạn có một trong các tình huống sau:

- bạn có file export workflow `.json` từ `n8n`
- bạn muốn thêm, bớt, hoặc sửa node trong workflow
- bạn muốn sửa expression, mapping, credentials reference, settings, hoặc connections
- bạn vừa import workflow vào `n8n` và bị lỗi
- bạn có execution log, stack trace, hoặc raw error text cần map ngược về node cần sửa
- bạn muốn Codex tạo patch nhỏ, an toàn, thay vì rewrite cả workflow

Không phải lúc nào cũng cần skill này. Nếu bạn chỉ hỏi kiến thức chung về `n8n`, hoặc chỉ muốn giải thích một node conceptually, thì không cần.

## Typical Outcomes

Khi dùng đúng ngữ cảnh, skill thường giúp trả về:

- node nào đáng kiểm tra trước
- upstream nào cần soi tiếp
- expression refs nào cần verify
- file JSON đã sửa với phạm vi thay đổi nhỏ
- diff trước/sau để xem có drift ngoài ý muốn không
- note ngắn về rủi ro khi import lại

## Example Usage

Ví dụ prompt trực tiếp với Codex:

```text
Use $n8n-workflow-json to inspect this exported n8n workflow JSON, find why it fails after import, and update the file safely.
```

```text
Use $n8n-workflow-json to read workflow.json and this pasted n8n error, identify the most likely failing node, and propose the smallest JSON fix.
```

```text
Use $n8n-workflow-json to add one HTTP Request node after "Get Leads", wire it correctly, and keep all existing node names stable.
```

```text
Use $n8n-workflow-json to compare workflow.before.json and workflow.json, explain the risky changes, and verify no expression refs are broken.
```

```text
Use $n8n-workflow-json to triage this execution log and give me an edit plan: fix node, inspect upstream, verify expression refs, then update the workflow JSON.
```

## Bundled Helpers

Skill này hiện đi kèm các script chính:

- `analyze_workflow.py`: phân tích graph, node, connections, credentials, expression refs
- `triage_execution_text.py`: đọc pasted error hoặc execution JSON, rồi xếp hạng node đáng nghi và sinh edit plan
- `workflow_diff.py`: diff workflow trước/sau theo logic `n8n`

Bạn không nhất thiết phải chạy tay các script này, nhưng chúng là các guardrail mà skill dùng để giữ thay đổi chính xác hơn.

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
