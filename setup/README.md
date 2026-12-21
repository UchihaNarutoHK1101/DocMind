# setup/

Hai loại file này không ghi thẳng được vào chỗ thật khi tạo scaffold từ xa, nên tạm để ở đây:

- `Makefile.txt` → chuyển thành `Makefile` ở thư mục gốc dự án
- `github-workflows/*.yml` → chuyển vào `.github/workflows/`

Việc đầu tiên trong phiên Claude Code: nhờ Claude Code chuyển chúng về đúng chỗ rồi xóa thư mục `setup/` (hoặc tự làm bằng PowerShell:
`Move-Item setup\Makefile.txt Makefile; New-Item -ItemType Directory .github\workflows -Force; Move-Item setup\github-workflows\*.yml .github\workflows\`).
