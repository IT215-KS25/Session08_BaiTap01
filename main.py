from fastapi import FastAPI, status, HTTPException, Request, Query
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, field_validator
from typing import Any, Literal, Optional
from datetime import datetime, date

app = FastAPI()

carriers = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING"
    }
]

CarrierStatus = Literal["ACTIVE", "INACTIVE", "SUSPENDED"]
ShiftEnum = Literal["MORNING", "AFTERNOON", "NIGHT"]


# =============== Schemas ===============
class CarrierCreate(BaseModel):
    code: str
    name: str
    max_weight_capacity: int
    status: CarrierStatus

    @field_validator("code")
    @classmethod
    def validate_code(cls, code: str):
        code_stripped = code.strip()
        if not code_stripped:
            raise ValueError("code không được để rỗng")
        return code_stripped

    @field_validator("name")
    @classmethod
    def validate_name(cls, name: str):
        name_stripped = name.strip()
        if not name_stripped:
            raise ValueError("name không được để rỗng")
        if len(name_stripped) < 3:
            raise ValueError("name phải có độ dài tối thiểu 3 ký tự")
        return name_stripped

    @field_validator("max_weight_capacity")
    @classmethod
    def validate_max_weight_capacity(cls, value: int):
        if value <= 0:
            raise ValueError("max_weight_capacity phải là số nguyên lớn hơn 0")
        return value


class CarrierUpdate(CarrierCreate):
    pass


class ShipmentCreate(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int
    dispatch_date: date
    shift: ShiftEnum

    @field_validator("order_reference")
    @classmethod
    def validate_order_reference(cls, value: str):
        value_stripped = value.strip()
        if not value_stripped:
            raise ValueError("order_reference không được để rỗng")
        return value_stripped

    @field_validator("total_weight")
    @classmethod
    def validate_total_weight(cls, value: int):
        if value <= 0:
            raise ValueError("total_weight phải lớn hơn 0")
        return value


class APIResponse(BaseModel):
    status: str
    message: str
    data: Any | None = None
    error: Any | None = None
    timestamp: str
    path: str


# ============== API Response helper ===============
def create_response(status_code, status, message, data=None, error=None, path=""):
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status,
            "message": message,
            "data": data,
            "error": error,
            "timestamp": datetime.now().isoformat(),
            "path": path
        }
    )


# ============= Exception Handlers ==============
@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    return create_response(
        status_code=exc.status_code,
        status="fail",
        message=exc.detail,
        error=exc.detail,
        path=request.url.path
    )


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [
        {"field": ".".join(str(loc) for loc in e["loc"]), "message": e["msg"]}
        for e in exc.errors()
    ]
    return create_response(
        status_code=422,
        status="error",
        message="Dữ liệu không hợp lệ",
        error=errors,
        path=request.url.path
    )


# =============== Helpers ===============
def find_carrier(carrier_id: int):
    for carrier in carriers:
        if carrier["id"] == carrier_id:
            return carrier
    return None


def next_id(items: list[dict]) -> int:
    return max((item["id"] for item in items), default=0) + 1


# =============== Carriers ==================
@app.get("/carriers", tags=["Carriers"], status_code=status.HTTP_200_OK)
def get_carriers(
    request: Request,
    keyword: Optional[str] = Query(default=None),
    status_filter: Optional[CarrierStatus] = Query(default=None, alias="status"),
    min_weight: Optional[int] = Query(default=None),
):
    result = carriers

    if keyword:
        keyword_lower = keyword.lower()
        result = [
            c for c in result
            if keyword_lower in c["code"].lower() or keyword_lower in c["name"].lower()
        ]

    if status_filter:
        result = [c for c in result if c["status"] == status_filter]

    if min_weight is not None:
        result = [c for c in result if c["max_weight_capacity"] >= min_weight]

    return create_response(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Lấy danh sách đơn vị vận chuyển thành công",
        data=result,
        path=request.url.path
    )


@app.get("/carriers/{carrier_id}", tags=["Carriers"], status_code=status.HTTP_200_OK)
def get_carrier_by_id(carrier_id: int, request: Request):
    carrier = find_carrier(carrier_id)
    if not carrier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")

    return create_response(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Lấy thông tin đơn vị vận chuyển thành công",
        data=carrier,
        path=request.url.path
    )


@app.post("/carriers", tags=["Carriers"], status_code=status.HTTP_201_CREATED)
def create_carrier(payload: CarrierCreate, request: Request):
    if any(c["code"].lower() == payload.code.lower() for c in carriers):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mã code '{payload.code}' đã tồn tại"
        )

    new_carrier = {
        "id": next_id(carriers),
        "code": payload.code,
        "name": payload.name,
        "max_weight_capacity": payload.max_weight_capacity,
        "status": payload.status,
    }
    carriers.append(new_carrier)

    return create_response(
        status_code=status.HTTP_201_CREATED,
        status="success",
        message="Thêm đơn vị vận chuyển thành công",
        data=new_carrier,
        path=request.url.path
    )


@app.put("/carriers/{carrier_id}", tags=["Carriers"], status_code=status.HTTP_200_OK)
def update_carrier(carrier_id: int, payload: CarrierUpdate, request: Request):
    carrier = find_carrier(carrier_id)
    if not carrier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")

    if any(c["code"].lower() == payload.code.lower() and c["id"] != carrier_id for c in carriers):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mã code '{payload.code}' đã tồn tại"
        )

    carrier["code"] = payload.code
    carrier["name"] = payload.name
    carrier["max_weight_capacity"] = payload.max_weight_capacity
    carrier["status"] = payload.status

    return create_response(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Cập nhật đơn vị vận chuyển thành công",
        data=carrier,
        path=request.url.path
    )


@app.delete("/carriers/{carrier_id}", tags=["Carriers"], status_code=status.HTTP_200_OK)
def delete_carrier(carrier_id: int, request: Request):
    carrier = find_carrier(carrier_id)
    if not carrier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")

    carriers.remove(carrier)

    return create_response(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Xóa đơn vị vận chuyển thành công",
        data=None,
        path=request.url.path
    )


# =============== Shipments ==================
@app.get("/shipments", tags=["Shipments"], status_code=status.HTTP_200_OK)
def get_shipments(request: Request):
    return create_response(
        status_code=status.HTTP_200_OK,
        status="success",
        message="Lấy danh sách chuyến giao hàng thành công",
        data=shipments,
        path=request.url.path
    )


@app.post("/shipments", tags=["Shipments"], status_code=status.HTTP_201_CREATED)
def create_shipment(payload: ShipmentCreate, request: Request):
    carrier = find_carrier(payload.carrier_id)
    if not carrier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")

    if carrier["status"] != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Đơn vị vận chuyển hiện không ở trạng thái ACTIVE"
        )

    if payload.total_weight > carrier["max_weight_capacity"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Khối lượng chuyến hàng vượt quá năng lực vận chuyển tối đa của đối tác"
        )

    dispatch_date_str = payload.dispatch_date.isoformat()
    duplicated = any(
        s["carrier_id"] == payload.carrier_id
        and s["dispatch_date"] == dispatch_date_str
        and s["shift"] == payload.shift
        for s in shipments
    )
    if duplicated:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Đối tác vận chuyển đã có lịch điều phối trong ngày và ca làm việc này"
        )

    new_shipment = {
        "id": next_id(shipments),
        "carrier_id": payload.carrier_id,
        "order_reference": payload.order_reference,
        "total_weight": payload.total_weight,
        "dispatch_date": dispatch_date_str,
        "shift": payload.shift,
    }
    shipments.append(new_shipment)

    return create_response(
        status_code=status.HTTP_201_CREATED,
        status="success",
        message="Khởi tạo chuyến giao hàng thành công",
        data=new_shipment,
        path=request.url.path
    )