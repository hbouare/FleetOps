from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select

from app.core.config import settings
from app.dependencies import CurrentUser, DbDep, require_roles
from app.maintenance_alerts import alerts, maintenances
from app.models import Assignment, Driver, RoleName, User, Vehicle, VehicleStatus
from app.operational_records import documents, expenses, fuel, incidents
from app.schemas import (
    AssignmentCreate,
    AssignmentEnd,
    AssignmentOut,
    AssignmentPage,
    AssignmentUpdate,
    DashboardOut,
    DriverCreate,
    DriverOut,
    DriverPage,
    DriverUpdate,
    LoginIn,
    Page,
    TokenOut,
    UserOut,
    VehicleCreate,
    VehicleOut,
    VehicleUpdate,
)
from app.security import create_token, decode_token, verify_password
from app.services import (
    archive_driver,
    create_assignment,
    create_driver,
    create_vehicle,
    dashboard,
    end_assignment,
    update_assignment,
    update_driver,
    update_vehicle,
)
from app.services import archive_vehicle as archive_vehicle_service
from app.users_profile import audit, organization, profile, users

router = APIRouter(prefix="/api/v1")
auth = APIRouter(prefix="/auth", tags=["auth"])


@auth.post("/login", response_model=TokenOut, summary="Connexion")
def login(data: LoginIn, response: Response, db: DbDep) -> dict:
    user = db.scalar(select(User).where(func.lower(User.email) == str(data.email).strip().lower()))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=401, detail={"code": "INVALID_CREDENTIALS", "message": "Identifiants invalides.", "details": {}}
        )
    if not user.is_active:
        raise HTTPException(
            status_code=401, detail={"code": "USER_INACTIVE", "message": "Compte indisponible.", "details": {}}
        )
    user.last_login_at = datetime.now(UTC)
    audit(db, user, "auth.login", "user", user.id)
    db.commit()
    access = create_token(str(user.id), "access", timedelta(minutes=settings.access_token_minutes), user.token_version)
    refresh = create_token(str(user.id), "refresh", timedelta(days=settings.refresh_token_days), user.token_version)
    response.set_cookie(
        "refresh_token",
        refresh,
        httponly=True,
        samesite=settings.cookie_samesite,
        secure=settings.cookie_secure,
        max_age=settings.refresh_token_days * 86400,
        path="/api/v1/auth",
    )
    return {"access_token": access, "user": user}


@auth.post("/refresh", response_model=TokenOut)
def refresh(response: Response, db: DbDep, refresh_token: Annotated[str | None, Cookie()] = None) -> dict:
    if not refresh_token:
        raise HTTPException(
            status_code=401, detail={"code": "REFRESH_REQUIRED", "message": "Session expirée.", "details": {}}
        )
    try:
        user_id, token_version = decode_token(refresh_token, "refresh")
    except Exception as exc:
        raise HTTPException(
            status_code=401, detail={"code": "INVALID_REFRESH", "message": "Session invalide.", "details": {}}
        ) from exc
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=401, detail={"code": "USER_NOT_FOUND", "message": "Compte introuvable.", "details": {}}
        )
    if not user.is_active or user.archived_at is not None:
        raise HTTPException(
            status_code=401, detail={"code": "USER_INACTIVE", "message": "Compte indisponible.", "details": {}}
        )
    if user.token_version != token_version:
        raise HTTPException(
            status_code=401, detail={"code": "INVALID_REFRESH", "message": "Session révoquée.", "details": {}}
        )
    return {
        "access_token": create_token(
            str(user.id), "access", timedelta(minutes=settings.access_token_minutes), user.token_version
        ),
        "user": user,
    }


@auth.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(
        "refresh_token",
        path="/api/v1/auth",
        secure=settings.cookie_secure,
        httponly=True,
        samesite=settings.cookie_samesite,
    )


@auth.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


vehicles = APIRouter(
    prefix="/vehicles", tags=["vehicles"], dependencies=[Depends(require_roles(RoleName.ADMIN, RoleName.MANAGER))]
)


@vehicles.get("", response_model=Page)
def list_vehicles(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[VehicleStatus | None, Query()] = None,
    site: Annotated[str | None, Query(max_length=100)] = None,
    sort_by: Annotated[
        Literal["registration", "brand", "model", "year", "current_mileage", "status", "site", "created_at"],
        Query(),
    ] = "registration",
    sort_dir: Annotated[Literal["asc", "desc"], Query()] = "asc",
) -> dict:
    query = select(Vehicle).where(Vehicle.archived_at.is_(None))
    count = select(func.count(Vehicle.id)).where(Vehicle.archived_at.is_(None))
    if search:
        term = f"%{search}%"
        condition = or_(
            Vehicle.registration.ilike(term),
            Vehicle.brand.ilike(term),
            Vehicle.model.ilike(term),
            Vehicle.vin.ilike(term),
        )
        query = query.where(condition)
        count = count.where(condition)
    if status:
        query = query.where(Vehicle.status == status)
        count = count.where(Vehicle.status == status)
    if site:
        query = query.where(Vehicle.site.ilike(site))
        count = count.where(Vehicle.site.ilike(site))
    sort_columns = {
        "registration": Vehicle.registration,
        "brand": Vehicle.brand,
        "model": Vehicle.model,
        "year": Vehicle.year,
        "current_mileage": Vehicle.current_mileage,
        "status": Vehicle.status,
        "site": Vehicle.site,
        "created_at": Vehicle.created_at,
    }
    sort_column = sort_columns[sort_by]
    order = sort_column.desc() if sort_dir == "desc" else sort_column.asc()
    return {
        "items": db.scalars(
            query.order_by(order, Vehicle.id.asc()).offset((page - 1) * page_size).limit(page_size)
        ).all(),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@vehicles.post("", response_model=VehicleOut, status_code=201)
def add_vehicle(data: VehicleCreate, db: DbDep) -> Vehicle:
    return create_vehicle(db, data)


@vehicles.get("/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(vehicle_id: int, db: DbDep) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if not vehicle or vehicle.archived_at:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "VEHICLE_NOT_FOUND",
                "message": "Véhicule introuvable.",
                "details": {"vehicle_id": vehicle_id},
            },
        )
    return vehicle


@vehicles.put("/{vehicle_id}", response_model=VehicleOut)
def edit_vehicle(vehicle_id: int, data: VehicleUpdate, db: DbDep) -> Vehicle:
    vehicle = get_vehicle(vehicle_id, db)
    return update_vehicle(db, vehicle, data)


@vehicles.delete("/{vehicle_id}", status_code=204)
def archive_vehicle(vehicle_id: int, db: DbDep) -> None:
    vehicle = get_vehicle(vehicle_id, db)
    archive_vehicle_service(db, vehicle)


drivers = APIRouter(
    prefix="/drivers", tags=["drivers"], dependencies=[Depends(require_roles(RoleName.ADMIN, RoleName.MANAGER))]
)


@drivers.get("", response_model=DriverPage)
def list_drivers(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[str | None, Query(max_length=30)] = None,
    site: Annotated[str | None, Query(max_length=100)] = None,
    sort_by: Annotated[
        Literal["last_name", "first_name", "email", "license_expiry", "status", "site", "created_at"], Query()
    ] = "last_name",
    sort_dir: Annotated[Literal["asc", "desc"], Query()] = "asc",
) -> dict:
    query = select(Driver).where(Driver.status != "archived")
    count = select(func.count(Driver.id)).where(Driver.status != "archived")
    if search:
        term = f"%{search}%"
        condition = or_(
            Driver.first_name.ilike(term),
            Driver.last_name.ilike(term),
            Driver.email.ilike(term),
            Driver.license_number.ilike(term),
        )
        query, count = query.where(condition), count.where(condition)
    if status:
        query, count = query.where(Driver.status == status), count.where(Driver.status == status)
    if site:
        query, count = query.where(Driver.site.ilike(site)), count.where(Driver.site.ilike(site))
    sort_columns = {
        "last_name": Driver.last_name,
        "first_name": Driver.first_name,
        "email": Driver.email,
        "license_expiry": Driver.license_expiry,
        "status": Driver.status,
        "site": Driver.site,
        "created_at": Driver.created_at,
    }
    column = sort_columns[sort_by]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": db.scalars(query.order_by(order, Driver.id).offset((page - 1) * page_size).limit(page_size)).all(),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@drivers.post("", response_model=DriverOut, status_code=201)
def add_driver(data: DriverCreate, db: DbDep) -> Driver:
    return create_driver(db, data)


@drivers.get("/{driver_id}", response_model=DriverOut)
def get_driver(driver_id: int, db: DbDep) -> Driver:
    driver = db.get(Driver, driver_id)
    if driver is None or driver.status == "archived":
        raise HTTPException(
            status_code=404,
            detail={
                "code": "DRIVER_NOT_FOUND",
                "message": "Conducteur introuvable.",
                "details": {"driver_id": driver_id},
            },
        )
    return driver


@drivers.put("/{driver_id}", response_model=DriverOut)
def edit_driver(driver_id: int, data: DriverUpdate, db: DbDep) -> Driver:
    return update_driver(db, get_driver(driver_id, db), data)


@drivers.delete("/{driver_id}", status_code=204)
def delete_driver(driver_id: int, db: DbDep) -> None:
    archive_driver(db, get_driver(driver_id, db))


assignments = APIRouter(
    prefix="/assignments",
    tags=["assignments"],
    dependencies=[Depends(require_roles(RoleName.ADMIN, RoleName.MANAGER))],
)


@assignments.get("", response_model=AssignmentPage)
def list_assignments(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[str | None, Query(max_length=30)] = None,
    vehicle_id: Annotated[int | None, Query(gt=0)] = None,
    driver_id: Annotated[int | None, Query(gt=0)] = None,
    sort_by: Annotated[Literal["starts_at", "planned_ends_at", "status", "created_at"], Query()] = "starts_at",
    sort_dir: Annotated[Literal["asc", "desc"], Query()] = "desc",
) -> dict:
    query = select(Assignment).join(Vehicle).join(Driver)
    count = select(func.count(Assignment.id)).join(Vehicle).join(Driver)
    if search:
        term = f"%{search}%"
        condition = or_(Vehicle.registration.ilike(term), Driver.first_name.ilike(term), Driver.last_name.ilike(term))
        query, count = query.where(condition), count.where(condition)
    for condition in [
        Assignment.status == status if status else None,
        Assignment.vehicle_id == vehicle_id if vehicle_id else None,
        Assignment.driver_id == driver_id if driver_id else None,
    ]:
        if condition is not None:
            query, count = query.where(condition), count.where(condition)
    sort_columns = {
        "starts_at": Assignment.starts_at,
        "planned_ends_at": Assignment.planned_ends_at,
        "status": Assignment.status,
        "created_at": Assignment.created_at,
    }
    column = sort_columns[sort_by]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": db.scalars(query.order_by(order, Assignment.id).offset((page - 1) * page_size).limit(page_size)).all(),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@assignments.post("", response_model=AssignmentOut, status_code=201)
def add_assignment(data: AssignmentCreate, db: DbDep) -> Assignment:
    return create_assignment(db, data)


@assignments.get("/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: int, db: DbDep) -> Assignment:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "ASSIGNMENT_NOT_FOUND", "message": "Affectation introuvable.", "details": {}},
        )
    return assignment


@assignments.put("/{assignment_id}", response_model=AssignmentOut)
def edit_assignment(assignment_id: int, data: AssignmentUpdate, db: DbDep) -> Assignment:
    return update_assignment(db, get_assignment(assignment_id, db), data)


@assignments.post("/{assignment_id}/end", response_model=AssignmentOut)
def close_assignment(assignment_id: int, data: AssignmentEnd, db: DbDep) -> Assignment:
    return end_assignment(db, get_assignment(assignment_id, db), data)


dashboard_router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@dashboard_router.get("", response_model=DashboardOut)
def dashboard_view(db: DbDep, user: CurrentUser) -> dict:
    return dashboard(db)


router.include_router(auth)
router.include_router(vehicles)
router.include_router(drivers)
router.include_router(assignments)
router.include_router(maintenances)
router.include_router(alerts)
router.include_router(documents)
router.include_router(fuel)
router.include_router(incidents)
router.include_router(expenses)
router.include_router(users)
router.include_router(profile)
router.include_router(organization)
router.include_router(dashboard_router)
