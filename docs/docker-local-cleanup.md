# Quy trình dọn dung lượng Docker local (TikPulse AI)

## 1. Khi nào pull từ Docker Hub thay vì build local
- **Ưu tiên pull từ Docker Hub** (`docker compose -f docker-compose.prod.yml pull && docker compose -f docker-compose.prod.yml up -d`) khi code đã push lên `main` và GitHub Actions đã build xong.
- **Chỉ build local** khi cần kiểm tra thay đổi chưa push lên GitHub.
- Với backend Python, `docker-compose.yml` đã mount `./backend/app:/app/app` kèm `--reload`, nên sửa code backend **không cần** `docker compose build`.

## 2. Dọn an toàn sau mỗi lần build local
Chạy script mặc định (không xóa image `development-*` đang dùng, không xóa volume `development_model_cache`):

```powershell
.\scripts\docker-cleanup.ps1
```

Hoặc chạy tay:
```powershell
docker builder prune -af
docker image prune -f
docker system df
```

## 3. Kiểm tra dung lượng ổ đĩa & file đĩa ảo VHDX
```powershell
Get-PSDrive C
docker system df
Get-Item "$env:LOCALAPPDATA\Docker\wsl\disk\docker_data.vhdx" | Select-Object Name, @{N='SizeGB';E={[math]::Round($_.Length/1GB,2)}}
```

## 4. Quy trình nén sâu file đĩa ảo `docker_data.vhdx`
Khi `docker_data.vhdx` lớn hơn dung lượng Docker đang dùng trên **5 GB**:
1. (Tùy chọn) Chạy `fstrim` trong WSL2 trước khi tắt Docker.
2. **Đóng Docker Desktop** hoàn toàn (Quit Docker Desktop).
3. Chạy `wsl --shutdown` trong PowerShell.
4. Chạy script nén sâu:
   ```powershell
   .\scripts\docker-cleanup.ps1 -Mode compact
   ```

## 5. Tuyệt đối không xóa khi chưa có xác nhận
- Volume `development_model_cache` (không dùng `docker compose down -v`).
- Image/container `development-backend` và `development-frontend` đang chạy.
- Dữ liệu Supabase hoặc file `docker_data.vhdx`.
