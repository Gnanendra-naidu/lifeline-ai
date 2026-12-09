"""Regional warehouse inventories, fleet telemetry, and route corridor catalogs."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import Coordinates, VehicleStatus, VehicleTelemetry, VehicleType


@dataclass(frozen=True)
class SupplySpec:
    """Catalog metadata and unit weight for each relief supply item."""

    item_type: str
    label: str
    unit: str
    unit_weight_kg: float


SUPPLY_SPECS: dict[str, SupplySpec] = {
    "medical_kits": SupplySpec(
        item_type="medical_kits",
        label="Trauma & Emergency Medical Kits",
        unit="kits",
        unit_weight_kg=6.5,
    ),
    "clean_water_liters": SupplySpec(
        item_type="clean_water_liters",
        label="Purified Drinking Water",
        unit="liters",
        unit_weight_kg=1.0,
    ),
    "food_rations": SupplySpec(
        item_type="food_rations",
        label="High-Energy Food Rations",
        unit="packs",
        unit_weight_kg=1.8,
    ),
    "generators": SupplySpec(
        item_type="generators",
        label="Portable Field Generators (5kVA)",
        unit="units",
        unit_weight_kg=68.0,
    ),
}


@dataclass(frozen=True)
class WarehouseRecord:
    """Regional relief logistics hub with current stockpile levels."""

    warehouse_id: str
    name: str
    city: str
    coordinates: Coordinates
    inventory: dict[str, int]


WAREHOUSES: list[WarehouseRecord] = [
    WarehouseRecord(
        warehouse_id="WH-VIZAG-PORT",
        name="Visakhapatnam Coastal Relief Depot",
        city="Visakhapatnam",
        coordinates=Coordinates(lat=17.6868, lon=83.2185),
        inventory={
            "medical_kits": 260,
            "clean_water_liters": 18000,
            "food_rations": 6500,
            "generators": 24,
        },
    ),
    WarehouseRecord(
        warehouse_id="WH-VJA-CENTRAL",
        name="Vijayawada Inland Logistics Hub",
        city="Vijayawada",
        coordinates=Coordinates(lat=16.5062, lon=80.6480),
        inventory={
            "medical_kits": 420,
            "clean_water_liters": 32000,
            "food_rations": 11000,
            "generators": 40,
        },
    ),
    WarehouseRecord(
        warehouse_id="WH-BLR-YEL",
        name="Bengaluru Yelahanka Emergency Hub",
        city="Bengaluru",
        coordinates=Coordinates(lat=13.1007, lon=77.5963),
        inventory={
            "medical_kits": 500,
            "clean_water_liters": 40000,
            "food_rations": 14000,
            "generators": 48,
        },
    ),
    WarehouseRecord(
        warehouse_id="WH-MYS-SOUTH",
        name="Mysuru Southern Relief Staging Base",
        city="Mysuru",
        coordinates=Coordinates(lat=12.2958, lon=76.6394),
        inventory={
            "medical_kits": 310,
            "clean_water_liters": 24000,
            "food_rations": 8500,
            "generators": 26,
        },
    ),
    WarehouseRecord(
        warehouse_id="WH-KOZ-AIR",
        name="Kozhikode Forward Airlift & Medical Base",
        city="Kozhikode",
        coordinates=Coordinates(lat=11.1368, lon=75.9553),
        inventory={
            "medical_kits": 340,
            "clean_water_liters": 15000,
            "food_rations": 7200,
            "generators": 18,
        },
    ),
    WarehouseRecord(
        warehouse_id="WH-COK-NAVAL",
        name="Kochi Maritime & Heavy Relief Store",
        city="Kochi",
        coordinates=Coordinates(lat=9.9312, lon=76.2673),
        inventory={
            "medical_kits": 450,
            "clean_water_liters": 30000,
            "food_rations": 12000,
            "generators": 35,
        },
    ),
]

WAREHOUSE_MAP: dict[str, WarehouseRecord] = {
    wh.warehouse_id: wh for wh in WAREHOUSES
}


def get_initial_fleet() -> list[VehicleTelemetry]:
    """Return a fresh snapshot of the regional relief vehicle fleet."""
    return [
        VehicleTelemetry(
            vehicle_id="VEH-AP-01",
            callsign="GARUDA-AMPHIB-01",
            vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
            home_hub="Visakhapatnam Coastal Relief Depot",
            warehouse_id="WH-VIZAG-PORT",
            capacity_kg=8500.0,
            fuel_or_battery_pct=94.0,
            max_speed_kph=55.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=17.6901, lon=83.2240),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-AP-02",
            callsign="COASTAL-HAULER-02",
            vehicle_type=VehicleType.HEAVY_CARGO_4X4,
            home_hub="Visakhapatnam Coastal Relief Depot",
            warehouse_id="WH-VIZAG-PORT",
            capacity_kg=12000.0,
            fuel_or_battery_pct=91.0,
            max_speed_kph=65.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=17.6845, lon=83.2140),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-AP-03",
            callsign="TRISHUL-HELI-03",
            vehicle_type=VehicleType.RESCUE_HELICOPTER,
            home_hub="Vijayawada Inland Logistics Hub",
            warehouse_id="WH-VJA-CENTRAL",
            capacity_kg=2400.0,
            fuel_or_battery_pct=96.0,
            max_speed_kph=220.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=16.5304, lon=80.7968),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-AP-04",
            callsign="INLAND-CONVOY-04",
            vehicle_type=VehicleType.HEAVY_CARGO_4X4,
            home_hub="Vijayawada Inland Logistics Hub",
            warehouse_id="WH-VJA-CENTRAL",
            capacity_kg=14000.0,
            fuel_or_battery_pct=89.0,
            max_speed_kph=70.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=16.5090, lon=80.6510),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KA-01",
            callsign="KAVERI-AMPHIB-01",
            vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
            home_hub="Bengaluru Yelahanka Emergency Hub",
            warehouse_id="WH-BLR-YEL",
            capacity_kg=9000.0,
            fuel_or_battery_pct=95.0,
            max_speed_kph=52.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=13.1050, lon=77.6010),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KA-02",
            callsign="NANDI-4X4-02",
            vehicle_type=VehicleType.HEAVY_CARGO_4X4,
            home_hub="Bengaluru Yelahanka Emergency Hub",
            warehouse_id="WH-BLR-YEL",
            capacity_kg=11500.0,
            fuel_or_battery_pct=88.0,
            max_speed_kph=62.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=13.0990, lon=77.5920),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KA-03",
            callsign="VAYU-DRONE-03",
            vehicle_type=VehicleType.DRONE_CARGO,
            home_hub="Bengaluru Yelahanka Emergency Hub",
            warehouse_id="WH-BLR-YEL",
            capacity_kg=350.0,
            fuel_or_battery_pct=98.0,
            max_speed_kph=95.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=13.1030, lon=77.5990),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KL-01",
            callsign="SAHYADRI-HELI-01",
            vehicle_type=VehicleType.RESCUE_HELICOPTER,
            home_hub="Kozhikode Forward Airlift & Medical Base",
            warehouse_id="WH-KOZ-AIR",
            capacity_kg=2600.0,
            fuel_or_battery_pct=97.0,
            max_speed_kph=235.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=11.1390, lon=75.9510),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KL-02",
            callsign="MALABAR-HELI-02",
            vehicle_type=VehicleType.RESCUE_HELICOPTER,
            home_hub="Kozhikode Forward Airlift & Medical Base",
            warehouse_id="WH-KOZ-AIR",
            capacity_kg=2200.0,
            fuel_or_battery_pct=93.0,
            max_speed_kph=225.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=11.1340, lon=75.9590),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KL-03",
            callsign="NILGIRI-DRONE-03",
            vehicle_type=VehicleType.DRONE_CARGO,
            home_hub="Kozhikode Forward Airlift & Medical Base",
            warehouse_id="WH-KOZ-AIR",
            capacity_kg=420.0,
            fuel_or_battery_pct=99.0,
            max_speed_kph=90.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=11.1375, lon=75.9565),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KL-04",
            callsign="MYSURU-4X4-04",
            vehicle_type=VehicleType.HEAVY_CARGO_4X4,
            home_hub="Mysuru Southern Relief Staging Base",
            warehouse_id="WH-MYS-SOUTH",
            capacity_kg=10000.0,
            fuel_or_battery_pct=90.0,
            max_speed_kph=60.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=12.2970, lon=76.6410),
        ),
        VehicleTelemetry(
            vehicle_id="VEH-KL-05",
            callsign="KOCHI-AMPHIB-05",
            vehicle_type=VehicleType.AMPHIBIOUS_TRUCK,
            home_hub="Kochi Maritime & Heavy Relief Store",
            warehouse_id="WH-COK-NAVAL",
            capacity_kg=9500.0,
            fuel_or_battery_pct=92.0,
            max_speed_kph=54.0,
            status=VehicleStatus.STANDBY,
            coordinates=Coordinates(lat=9.9340, lon=76.2690),
        ),
    ]


@dataclass(frozen=True)
class CorridorTemplate:
    """Regional route corridor metadata between a warehouse and disaster region."""

    corridor_id: str
    region_code: str
    corridor_name: str
    origin_warehouse_id: str
    transport_mode: str  # "ROAD" | "AMPHIBIOUS" | "AIR"
    distance_km: float
    base_speed_kph: float
    waypoints: tuple[str, ...]
    exposed_roads: tuple[str, ...]
    flood_vulnerable: bool
    landslide_vulnerable: bool


CORRIDOR_TEMPLATES: list[CorridorTemplate] = [
    # Visakhapatnam Cyclone corridors
    CorridorTemplate(
        corridor_id="COR-VIZAG-BEACH-RD",
        region_code="VIZAG",
        corridor_name="RK Beach - Bheemunipatnam Coastal Highway",
        origin_warehouse_id="WH-VIZAG-PORT",
        transport_mode="ROAD",
        distance_km=24.0,
        base_speed_kph=48.0,
        waypoints=("Visakhapatnam Port", "RK Beach Road", "Rushikonda", "Bheemunipatnam"),
        exposed_roads=("NH-16 Coastal Stretch", "Beach Road Surge Zone"),
        flood_vulnerable=True,
        landslide_vulnerable=False,
    ),
    CorridorTemplate(
        corridor_id="COR-VIZAG-INLAND-BYPASS",
        region_code="VIZAG",
        corridor_name="Anandapuram Elevated Inland Bypass Corridor",
        origin_warehouse_id="WH-VIZAG-PORT",
        transport_mode="AMPHIBIOUS",
        distance_km=34.5,
        base_speed_kph=44.0,
        waypoints=(
            "Visakhapatnam Port",
            "NAD Junction",
            "Pendurthi",
            "Anandapuram",
            "Coastal Shelter Zone",
        ),
        exposed_roads=("Pendurthi Outer Arterial",),
        flood_vulnerable=False,
        landslide_vulnerable=False,
    ),
    CorridorTemplate(
        corridor_id="COR-VIZAG-AIR-CORRIDOR",
        region_code="VIZAG",
        corridor_name="Vijayawada - Visakhapatnam Aerial Relief Corridor",
        origin_warehouse_id="WH-VJA-CENTRAL",
        transport_mode="AIR",
        distance_km=318.0,
        base_speed_kph=215.0,
        waypoints=("Vijayawada Heliport", "Rajahmundry Airspace", "Visakhapatnam Shelter Dropzone"),
        exposed_roads=(),
        flood_vulnerable=False,
        landslide_vulnerable=False,
    ),
    # Bengaluru Flash Flood corridors
    CorridorTemplate(
        corridor_id="COR-BLR-ORR-SILK",
        region_code="BLR",
        corridor_name="Outer Ring Road - Silk Board Direct Arterial",
        origin_warehouse_id="WH-BLR-YEL",
        transport_mode="ROAD",
        distance_km=28.0,
        base_speed_kph=42.0,
        waypoints=("Yelahanka Hub", "Hebbal Flyover", "KR Puram", "Bellandur ORR", "Silk Board"),
        exposed_roads=("ORR Bellandur Underpass", "Silk Board Junction", "Ecospace Drain Crossing"),
        flood_vulnerable=True,
        landslide_vulnerable=False,
    ),
    CorridorTemplate(
        corridor_id="COR-BLR-ELEVATED-AMPHIB",
        region_code="BLR",
        corridor_name="Hebbal - MG Road - Koramangala High-Ground Amphibious Route",
        origin_warehouse_id="WH-BLR-YEL",
        transport_mode="AMPHIBIOUS",
        distance_km=31.2,
        base_speed_kph=38.0,
        waypoints=(
            "Yelahanka Hub",
            "Elevated NH-44",
            "Mekhri Circle",
            "MG Road",
            "Koramangala Staging",
        ),
        exposed_roads=("Koramangala 4th Block Culvert",),
        flood_vulnerable=False,
        landslide_vulnerable=False,
    ),
    CorridorTemplate(
        corridor_id="COR-BLR-UAV-CORRIDOR",
        region_code="BLR",
        corridor_name="Yelahanka - Bellandur Low-Altitude UAV Medical Corridor",
        origin_warehouse_id="WH-BLR-YEL",
        transport_mode="AIR",
        distance_km=23.5,
        base_speed_kph=90.0,
        waypoints=("Yelahanka Helipad", "Jakku Air Corridor", "Bellandur Relief Pad"),
        exposed_roads=(),
        flood_vulnerable=False,
        landslide_vulnerable=False,
    ),
    # Wayanad Landslide Airlift corridors
    CorridorTemplate(
        corridor_id="COR-WAY-THAMARASSERY",
        region_code="WAYANAD",
        corridor_name="NH-766 Thamarassery Ghat Hairpin Road",
        origin_warehouse_id="WH-KOZ-AIR",
        transport_mode="ROAD",
        distance_km=72.0,
        base_speed_kph=34.0,
        waypoints=("Kozhikode", "Adivaram", "Thamarassery Ghat", "Vythiri", "Meppadi"),
        exposed_roads=("NH-766 Thamarassery Ghat", "Chooralmala Bailey Bridge Approach"),
        flood_vulnerable=True,
        landslide_vulnerable=True,
    ),
    CorridorTemplate(
        corridor_id="COR-WAY-HELI-AIRLIFT",
        region_code="WAYANAD",
        corridor_name="Kozhikode - Meppadi High-Elevation Helipad Airlift Corridor",
        origin_warehouse_id="WH-KOZ-AIR",
        transport_mode="AIR",
        distance_km=56.0,
        base_speed_kph=220.0,
        waypoints=(
            "Kozhikode Airbase",
            "Nilambur Ridge Vector",
            "Kalpetta Helipad",
            "Meppadi Trauma LZ",
        ),
        exposed_roads=(),
        flood_vulnerable=False,
        landslide_vulnerable=False,
    ),
    CorridorTemplate(
        corridor_id="COR-WAY-MYS-DETOUR",
        region_code="WAYANAD",
        corridor_name="Mysuru - Gundlupet - Sulthan Bathery East Ridge Detour",
        origin_warehouse_id="WH-MYS-SOUTH",
        transport_mode="ROAD",
        distance_km=128.0,
        base_speed_kph=45.0,
        waypoints=("Mysuru Base", "Nanjangud", "Gundlupet", "Sulthan Bathery", "Kalpetta"),
        exposed_roads=("Bandipur Night Transit Gate",),
        flood_vulnerable=False,
        landslide_vulnerable=False,
    ),
]
