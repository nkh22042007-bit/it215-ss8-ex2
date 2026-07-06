import re
from datetime import date
from enum import Enum
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator

app = FastAPI(title="IT Asset Management API")

# ==========================================
# 1. ENUMS & ENUMERATIONS
# ==========================================
class AssetStatus(str, Enum):
    READY = "READY"
    ALLOCATED = "ALLOCATED"
    REPAIRING = "REPAIRING"
    SCRAPPED = "SCRAPPED"

# ==========================================
# 2. DATA MODELS (PYDANTIC)
# ==========================================

# Schema cho Tài sản Thiết bị (Assets)
class Asset(BaseModel):
    id: int
    serial_number: str = Field(..., description="Mã serial duy nhất")
    model: str = Field(..., min_length=2, max_length=255, description="Tên model từ 2-255 ký tự")
    stock_available: int = Field(..., ge=0, description="Số lượng tồn kho thực tế >= 0")
    status: AssetStatus

# Schema tạo mới hoặc cập nhật Asset (Không cần nhập id)
class AssetCreateUpdate(BaseModel):
    serial_number: str
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: AssetStatus

# Schema cho Nghiệp vụ Cấp phát (Allocations)
class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(..., gt=0, description="Số lượng cấp phát phải > 0")
    start_date: date
    duration_months: int = Field(..., ge=1, le=12, description="Thời gian thuê từ 1 đến 12 tháng")

    @field_validator('employee_email')
    @classmethod
    def validate_email(cls, v: str) -> str:
        # Regex kiểm tra định dạng email chuẩn theo yêu cầu đề bài
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(email_regex, v):
            raise ValueError("Định dạng email không hợp lệ")
        return v

class Allocation(BaseModel):
    id: int
    asset_id: int
    employee_email: str
    allocated_quantity: int
    start_date: date
    duration_months: int

# ==========================================
# 3. MOCK DATA (Dữ liệu mẫu từ đề bài)
# ==========================================
assets_db: List[Asset] = [
    Asset(id=1, serial_number="SN-MAC-01", model="MacBook Pro M3", stock_available=5, status=AssetStatus.READY),
    Asset(id=2, serial_number="SN-DELL-02", model="Dell UltraSharp 27", stock_available=10, status=AssetStatus.READY),
    Asset(id=3, serial_number="SN-THINK-03", model="ThinkPad X1 Carbon", stock_available=0, status=AssetStatus.REPAIRING)
]

allocations_db: List[Allocation] = [
    Allocation(
        id=1,
        asset_id=1,
        employee_email="dan.nguyen@company.com",
        allocated_quantity=2,
        start_date=date(2026, 7, 2),
        duration_months=12
    )
]

# Biến đếm tự tăng cho ID
asset_id_counter = 4
allocation_id_counter = 2

# ==========================================
# 4. API ENDPOINTS
# ==========================================

# --- DANH MỤC TÀI SẢN (ASSETS) ---

# [POST] /assets - Khai báo tài sản thiết bị mới
@app.post("/assets", response_model=Asset, status_code=status.HTTP_201_CREATED)
def create_asset(asset_in: AssetCreateUpdate):
    global asset_id_counter
    # Quy tắc: serial_number phải là duy nhất
    if any(a.serial_number == asset_in.serial_number for a in assets_db):
        raise HTTPException(status_code=400, detail="Serial number đã tồn tại trên hệ thống")
    
    new_asset = Asset(
        id=asset_id_counter,
        serial_number=asset_in.serial_number,
        model=asset_in.model,
        stock_available=asset_in.stock_available,
        status=asset_in.status
    )
    assets_db.append(new_asset)
    asset_id_counter += 1
    return new_asset

# [GET] /assets - Xem danh mục thiết bị + Tìm kiếm nâng cao & bộ lọc
@app.get("/assets", response_model=List[Asset])
def get_assets(
    keyword: Optional[str] = Query(None, description="Tìm kiếm theo serial_number hoặc model"),
    status: Optional[AssetStatus] = Query(None, description="Lọc theo trạng thái hiện tại"),
    min_stock: Optional[int] = Query(None, description="Chỉ hiển thị thiết bị có tồn kho thực tế >= giá trị này")
):
    filtered_assets = assets_db
    
    if keyword:
        kw = keyword.lower()
        filtered_assets = [a for a in filtered_assets if kw in a.serial_number.lower() or kw in a.model.lower()]
        
    if status:
        filtered_assets = [a for a in filtered_assets if a.status == status]
        
    if min_stock is not None:
        filtered_assets = [a for a in filtered_assets if a.stock_available >= min_stock]
        
    return filtered_assets

# [GET] /assets/{asset_id} - Lấy thông tin chi tiết một tài sản
@app.get("/assets/{asset_id}", response_model=Asset)
def get_asset_by_id(asset_id: int):
    for asset in assets_db:
        if asset.id == asset_id:
            return asset
    raise HTTPException(status_code=404, detail="Asset not found")

# [PUT] /assets/{asset_id} - Cập nhật cấu hình thông tin tài sản
@app.put("/assets/{asset_id}", response_model=Asset)
def update_asset(asset_id: int, asset_in: AssetCreateUpdate):
    for asset in assets_db:
        if asset.id == asset_id:
            # Kiểm tra trùng serial_number với các thiết bị khác
            if any(a.serial_number == asset_in.serial_number and a.id != asset_id for a in assets_db):
                raise HTTPException(status_code=400, detail="Serial number đã trùng với thiết bị khác")
            
            asset.serial_number = asset_in.serial_number
            asset.model = asset_in.model
            asset.stock_available = asset_in.stock_available
            asset.status = asset_in.status
            return asset
            
    raise HTTPException(status_code=404, detail="Asset not found")

# [DELETE] /assets/{asset_id} - Xóa tài sản thiết bị khỏi hệ thống
@app.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: int):
    global assets_db
    for i, asset in enumerate(assets_db):
        if asset.id == asset_id:
            # (Tùy chọn) Có thể chặn xóa nếu thiết bị đang được cấp phát
            del assets_db[i]
            return
    raise HTTPException(status_code=404, detail="Asset not found")


# --- NGHIỆP VỤ CẤP PHÁT (ALLOCATIONS) ---

# [POST] /allocations - Thực hiện đăng ký cấp phát thiết bị
@app.post("/allocations", response_model=Allocation, status_code=status.HTTP_201_CREATED)
def create_allocation(alloc_in: AllocationCreate):
    global allocation_id_counter
    
    # Ràng buộc 1: asset_id phải tồn tại trong danh mục
    target_asset = None
    for asset in assets_db:
        if asset.id == alloc_in.asset_id:
            target_asset = asset
            break
            
    if not target_asset:
        raise HTTPException(status_code=400, detail="Thiết bị (asset_id) không tồn tại trên hệ thống")
    
    # Ràng buộc 2: Thiết bị phải có trạng thái kho khả dụng là READY
    if target_asset.status != AssetStatus.READY:
        raise HTTPException(status_code=400, detail="Thiết bị không ở trạng thái sẵn sàng (READY) để cấp phát")
        
    # Ràng buộc 3: Số lượng yêu cầu cấp phát không được vượt quá số lượng tồn kho thực tế
    if alloc_in.allocated_quantity > target_asset.stock_available:
        raise HTTPException(
            status_code=400, 
            detail=f"Số lượng yêu cầu ({alloc_in.allocated_quantity}) vượt quá tồn kho khả dụng ({target_asset.stock_available})"
        )
        
    # Trừ số lượng tồn kho sau khi cấp phát thành công
    target_asset.stock_available -= alloc_in.allocated_quantity
    
    # Nếu hết hàng trong kho thì cập nhật trạng thái sang ALLOCATED
    if target_asset.stock_available == 0:
        target_asset.status = AssetStatus.ALLOCATED

    # Lưu thông tin cấp phát mới
    new_allocation = Allocation(
        id=allocation_id_counter,
        asset_id=alloc_in.asset_id,
        employee_email=alloc_in.employee_email,
        allocated_quantity=alloc_in.allocated_quantity,
        start_date=alloc_in.start_date,
        duration_months=alloc_in.duration_months
    )
    allocations_db.append(new_allocation)
    allocation_id_counter += 1
    
    return new_allocation

# [GET] /allocations - Lấy danh sách lịch sử cấp phát
@app.get("/allocations", response_model=List[Allocation])
def get_allocations():
    return allocations_db