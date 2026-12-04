from pathlib import Path
r"""
Swappable MCP Bridge Adapter for CadCraft Studio 0.12 / BimCraft.
Uses httpx + mcp.client.streamable_http. Never logs or prints Bearer tokens.
"""
import asyncio
import csv
import json
import math
import os
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

DEFAULT_ENDPOINT = "http://127.0.0.1:47615/mcp"


TOKEN_CACHE_FILE = Path.home() / ".indiabim_token"

def save_token(token: str) -> None:
    tok = (token or "").strip()
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    if not tok:
        return
    os.environ["CADCRAFT_MCP_TOKEN"] = tok
    try:
        TOKEN_CACHE_FILE.write_text(tok, encoding="utf-8")
    except Exception:
        pass

def resolve_token(override_token: Optional[str] = None) -> str:
    tok = (override_token or os.environ.get("CADCRAFT_MCP_TOKEN", "")).strip()
    if not tok and TOKEN_CACHE_FILE.exists():
        try:
            tok = TOKEN_CACHE_FILE.read_text(encoding="utf-8").strip()
        except Exception:
            tok = ""
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    if tok and override_token:
        save_token(tok)
    return tok


def export_plumbing_sanitary_schedule(plan: Dict[str, Any], run_dir: str) -> Optional[str]:
    """Export plumbing_sanitary_vastu_schedule.csv with utilities, supply/drainage paths, and latrines."""
    vastu_utils = plan.get("vastu_utilities", {})
    if not vastu_utils.get("enabled"):
        return None

    csv_path = os.path.join(run_dir, "plumbing_sanitary_vastu_schedule.csv")
    try:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            # Header
            writer.writerow([
                "Category", "Name", "Type", "Level", "X_mm", "Y_mm", "Zone",
                "Diameter_mm", "Capacity_L", "Material", "Notes"
            ])

            # Utilities
            for u in vastu_utils.get("utilities", []):
                x, y = u.get("at", [0, 0])
                writer.writerow([
                    "Utility",
                    u.get("name", ""),
                    u.get("type", ""),
                    u.get("level", ""),
                    x, y,
                    u.get("zone", ""),
                    u.get("diameter_mm", ""),
                    u.get("capacity_litres", ""),
                    "",
                    u.get("notes", ""),
                ])

            # Latrines
            for lat in vastu_utils.get("latrines", []):
                x, y = lat.get("at", [0, 0])
                writer.writerow([
                    "Latrine",
                    lat.get("name", ""),
                    lat.get("type", ""),
                    lat.get("level", ""),
                    x, y,
                    "",
                    "",
                    "",
                    "",
                    lat.get("notes", ""),
                ])

            # Supply paths
            for sp in vastu_utils.get("supply_paths", []):
                pts = sp.get("points", [])
                for i, (px, py) in enumerate(pts):
                    writer.writerow([
                        "Supply Path",
                        sp.get("name", ""),
                        sp.get("system", ""),
                        "Plot/Terrace",
                        px, py,
                        "",
                        sp.get("diameter_mm", ""),
                        "",
                        sp.get("material", ""),
                        f"Point {i+1}/{len(pts)}: {sp.get('notes', '')}",
                    ])

            # Drainage paths
            for dp in vastu_utils.get("drainage_paths", []):
                pts = dp.get("points", [])
                for i, (px, py) in enumerate(pts):
                    writer.writerow([
                        "Drainage Path",
                        dp.get("name", ""),
                        dp.get("system", ""),
                        "Plot/Level",
                        px, py,
                        "",
                        dp.get("diameter_mm", ""),
                        "",
                        dp.get("material", ""),
                        f"Point {i+1}/{len(pts)}: {dp.get('notes', '')}",
                    ])

        return csv_path
    except Exception as e:
        print(f"[CadCraftAdapter] Failed to export plumbing schedule: {e}")
        return None


def _wall_segment(wall: Any) -> Optional[Tuple[float, float, float, float]]:
    if not isinstance(wall, dict):
        return None
    a = wall.get("start") or wall.get("a") or wall.get("p0")
    b = wall.get("b") or wall.get("end") or wall.get("p1")
    if (
        isinstance(a, (list, tuple))
        and isinstance(b, (list, tuple))
        and len(a) >= 2
        and len(b) >= 2
    ):
        try:
            return float(a[0]), float(a[1]), float(b[0]), float(b[1])
        except (TypeError, ValueError):
            return None
    return None


def _resolve_outer_edge_guids(
    walls: List[Dict[str, Any]],
    bx0: float,
    by0: float,
    bx1: float,
    by1: float,
) -> Dict[str, str]:
    resolved: Dict[str, str] = {}
    horiz: List[Tuple[str, float, float, float, float]] = []
    vert: List[Tuple[str, float, float, float, float]] = []

    for w in walls:
        if not isinstance(w, dict):
            continue
        guid = w.get("GlobalId") or w.get("id") or w.get("guid")
        seg = _wall_segment(w)
        if not guid or not seg:
            continue
        x0, y0, x1, y1 = seg
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        if dx >= dy:
            horiz.append((str(guid), x0, y0, x1, y1))
        else:
            vert.append((str(guid), x0, y0, x1, y1))

    if horiz:
        best_south = min(horiz, key=lambda item: (abs(((item[2] + item[4]) * 0.5) - by0), -abs(item[3] - item[1])))
        best_north = min(horiz, key=lambda item: (abs(((item[2] + item[4]) * 0.5) - by1), -abs(item[3] - item[1])))
        resolved["SOUTH"] = best_south[0]
        resolved["NORTH"] = best_north[0]

    if vert:
        best_west = min(vert, key=lambda item: (abs(((item[1] + item[3]) * 0.5) - bx0), -abs(item[4] - item[2])))
        best_east = min(vert, key=lambda item: (abs(((item[1] + item[3]) * 0.5) - bx1), -abs(item[4] - item[2])))
        resolved["WEST"] = best_west[0]
        resolved["EAST"] = best_east[0]

    return resolved


def _edge_segment(loop_pts: List[Tuple[float, float]], edge: str) -> Optional[Tuple[float, float, float, float]]:
    """Return the outer-wall loop segment closest to the given cardinal edge (NORTH/SOUTH/EAST/WEST)."""
    horiz: List[Tuple[Tuple[float, float], Tuple[float, float], float, float]] = []
    vert: List[Tuple[Tuple[float, float], Tuple[float, float], float, float]] = []
    for a, b in zip(loop_pts, loop_pts[1:] + loop_pts[:1]):
        x0, y0 = a
        x1, y1 = b
        if abs(y1 - y0) <= 1e-6:
            horiz.append((a, b, (y0 + y1) * 0.5, abs(x1 - x0)))
        elif abs(x1 - x0) <= 1e-6:
            vert.append((a, b, (x0 + x1) * 0.5, abs(y1 - y0)))
    key = (edge or "").upper()
    if key == "NORTH" and horiz:
        item = max(horiz, key=lambda i: i[2])
    elif key == "SOUTH" and horiz:
        item = min(horiz, key=lambda i: i[2])
    elif key == "EAST" and vert:
        item = max(vert, key=lambda i: i[2])
    elif key == "WEST" and vert:
        item = min(vert, key=lambda i: i[2])
    else:
        return None
    a, b = item[0], item[1]
    return (a[0], a[1], b[0], b[1])


def _segment_for_opening(
    op: Dict[str, Any],
    interior_walls: List[Dict[str, Any]],
    outer_loop: List[Tuple[float, float]],
) -> Optional[Tuple[float, float, float, float]]:
    """Resolve an opening's wall reference (wall_tag or outer_edge) to a raw (x0,y0,x1,y1) segment."""
    tag = op.get("wall_tag")
    if tag:
        for iw in interior_walls or []:
            if not isinstance(iw, dict) or iw.get("tag") != tag:
                continue
            pts = [(float(p[0]), float(p[1])) for p in iw.get("points", []) if isinstance(p, (list, tuple)) and len(p) >= 2]
            if len(pts) >= 2:
                return (pts[0][0], pts[0][1], pts[1][0], pts[1][1])
    edge = op.get("outer_edge")
    if edge and len(outer_loop) >= 2:
        return _edge_segment(outer_loop, edge)
    return None


class CadCraftAdapter:
    def __init__(self, endpoint: str = DEFAULT_ENDPOINT, token: Optional[str] = None):
        self.endpoint = endpoint.strip() or DEFAULT_ENDPOINT
        self.token = resolve_token(token)
        if not self.token:
            raise ValueError(
                "No Bearer token found. Set CADCRAFT_MCP_TOKEN in Windows Environment Variables "
                "or paste it into the MCP Bridge Token field in the UI."
            )
        self._headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json, text/event-stream",
        }
        self._timeout = httpx.Timeout(120.0, connect=5.0, read=90.0)

    @staticmethod
    def _extract_result(call_res: Any) -> Dict[str, Any]:
        if getattr(call_res, "isError", False):
            texts = [getattr(c, "text", str(c)) for c in getattr(call_res, "content", [])]
            return {"ok": False, "error": " | ".join(texts) or "Unknown MCP tool error"}

        structured = getattr(call_res, "structuredContent", None)
        if isinstance(structured, dict):
            return {"ok": True, **structured}

        texts = [getattr(c, "text", "") for c in getattr(call_res, "content", []) if getattr(c, "text", "")]
        combined = "\n".join(texts).strip()
        if combined.startswith("{") or combined.startswith("["):
            try:
                parsed = json.loads(combined)
                if isinstance(parsed, dict):
                    return {"ok": True, **parsed}
                return {"ok": True, "data": parsed}
            except json.JSONDecodeError:
                pass
        return {"ok": True, "text": combined}

    async def read_only_preflight(self) -> Dict[str, Any]:
        async with httpx.AsyncClient(headers=self._headers, timeout=self._timeout) as client:
            async with streamable_http_client(self.endpoint, http_client=client) as (read, write):
                async with ClientSession(read, write) as session:
                    init_res = await asyncio.wait_for(session.initialize(), timeout=20.0)
                    tools_res = await asyncio.wait_for(session.list_tools(), timeout=30.0)
                    apps = self._extract_result(await session.call_tool("studio_apps_list", {}))
                    windows = self._extract_result(await session.call_tool("studio_windows_list", {}))
                    bim_info = self._extract_result(await session.call_tool("bim_app_info", {}))
                    return {
                        "connected": True,
                        "server_info": str(getattr(init_res, "serverInfo", "CadCraft MCP")),
                        "tool_count": len(tools_res.tools),
                        "apps": apps,
                        "windows": windows,
                        "bim_app_info": bim_info,
                    }

    async def execute_parametric_plan(
        self,
        plan: Dict[str, Any],
        preview_only: bool = False,
        place_furniture: bool = True,
        run_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        log: List[Dict[str, Any]] = []

        async def run_tool(session: ClientSession, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
            res = await asyncio.wait_for(session.call_tool(name, args), timeout=60.0)
            parsed = self._extract_result(res)
            log.append({"tool": name, "preview": preview_only, "ok": parsed.get("ok", False), "result": parsed})
            return parsed

        async with httpx.AsyncClient(headers=self._headers, timeout=self._timeout) as client:
            async with streamable_http_client(self.endpoint, http_client=client) as (read, write):
                async with ClientSession(read, write) as session:
                    await asyncio.wait_for(session.initialize(), timeout=20.0)

                    lvl_res = await run_tool(session, "bim_levels_add", {
                        "elevations": plan["elevations_mm"],
                        "preview": preview_only,
                    })
                    if not lvl_res.get("ok"):
                        return {"ok": False, "stage": "levels", "error": lvl_res, "log": log}

                    desc = await run_tool(session, "bim_model_describe", {})
                    desc_data = desc
                    if not desc_data.get("levels") and isinstance(desc.get("text"), str):
                        try:
                            desc_data = json.loads(desc["text"])
                        except Exception:
                            desc_data = desc
                    raw_levels = (desc_data.get("levels") or []) + (lvl_res.get("levels") or [])
                    levels_by_elev = {}
                    for lv in raw_levels:
                        for elev_key in ("elevation", "elev", "z", "height"):
                            elev_value = lv.get(elev_key)
                            if elev_value is None:
                                continue
                            try:
                                elev = round(float(elev_value))
                            except (TypeError, ValueError):
                                continue
                            level_id = lv.get("GlobalId") or lv.get("name")
                            if level_id:
                                levels_by_elev[elev] = level_id
                                break

                    for st in plan["storeys"]:
                        elev = round(float(st["elevation_mm"]))
                        lvl_id = levels_by_elev.get(elev, st["level_name"])

                        await run_tool(session, "bim_floor_add", {
                            "level": lvl_id,
                            "points": st["slab_polygon"],
                            "kind": "concrete",
                            "use": "slab",
                            "thickness": 150,
                            "preview": preview_only,
                        })

                        # Collect ALL walls (outer + interior) with GlobalIds, level, coords, and tags
                        all_walls: List[Dict[str, Any]] = []
                        
                        # Outer walls from bim_walls_add
                        outer_wall_res = await run_tool(session, "bim_walls_add", {
                            "level": lvl_id,
                            "points": st["outer_wall_loop"],
                            "closed": True,
                            "type": st["outer_wall_type"],
                            "preview": preview_only,
                        })
                        outer_walls = outer_wall_res.get("walls") or outer_wall_res.get("created") or []
                        outer_loop = st["outer_wall_loop"]
                        outer_segments = list(zip(outer_loop, outer_loop[1:] + outer_loop[:1]))
                        for idx, ow in enumerate(outer_walls):
                            guid = (
                                ow.get("GlobalId") or ow.get("id") or ow.get("guid")
                                if isinstance(ow, dict)
                                else str(ow)
                            )
                            seg = _wall_segment(ow)
                            if not seg and idx < len(outer_segments):
                                start, end = outer_segments[idx]
                                seg = (float(start[0]), float(start[1]), float(end[0]), float(end[1]))
                            if guid and seg:
                                all_walls.append({
                                    "guid": guid,
                                    "level": lvl_id,
                                    "start": (seg[0], seg[1]),
                                    "end": (seg[2], seg[3]),
                                    "tag": None,  # outer walls have no tag
                                })

                        # Interior walls from bim_walls_add
                        wall_tag_to_guid: Dict[str, str] = {}
                        for iw in st["interior_walls"]:
                            iw_res = await run_tool(session, "bim_walls_add", {
                                "level": lvl_id,
                                "points": iw["points"],
                                "closed": False,
                                "type": iw["type"],
                                "preview": preview_only,
                            })
                            created_walls = iw_res.get("walls") or iw_res.get("created") or []
                            if created_walls and isinstance(created_walls, list):
                                for cw in created_walls:
                                    guid = cw.get("GlobalId") if isinstance(cw, dict) else str(cw)
                                    seg = _wall_segment(cw)
                                    if guid and seg:
                                        all_walls.append({
                                            "guid": guid,
                                            "level": lvl_id,
                                            "start": (seg[0], seg[1]),
                                            "end": (seg[2], seg[3]),
                                            "tag": iw["tag"],
                                        })
                                    if guid:
                                        wall_tag_to_guid[iw["tag"]] = guid

                        await run_tool(session, "bim_columns_add", {
                            "level": lvl_id,
                            "points": st["columns"],
                            "shape": "rect",
                            "width": 230,
                            "depth": 300,
                            "material": "concrete",
                            "preview": preview_only,
                        })

                        if not preview_only:
                            w_list_res = await run_tool(session, "bim_walls_list", {"level": lvl_id})
                            bx0 = float(plan["buildable_box_mm"]["x0"])
                            by0 = float(plan["buildable_box_mm"]["y0"])
                            bx1 = float(plan["buildable_box_mm"]["x1"])
                            by1 = float(plan["buildable_box_mm"]["y1"])
                            walls_list = w_list_res.get("walls") if isinstance(w_list_res.get("walls"), list) else []
                            outer_edge_guids = _resolve_outer_edge_guids(all_walls + walls_list, bx0, by0, bx1, by1)

                            for op in st["openings"]:
                                target_wall = (
                                    wall_tag_to_guid.get(op["wall_tag"])
                                    if "wall_tag" in op
                                    else outer_edge_guids.get(op.get("outer_edge", ""))
                                )
                                if not target_wall:
                                    log.append({"tool": "bim_opening_add", "ok": False, "error": f"Wall unresolved for {op}"})
                                    continue
                                op_args: Dict[str, Any] = {
                                    "wall": target_wall,
                                    "kind": op["kind"],
                                    "type": op["type"],
                                    "offset": op["offset"],
                                    "width": op["width"],
                                    "height": op["height"],
                                    "preview": False,
                                }
                                if "sill" in op:
                                    op_args["sill"] = op["sill"]
                                await run_tool(session, "bim_opening_add", op_args)

                        for stair in st.get("stairs", []):
                            await run_tool(session, "bim_stair_add", {
                                "level": lvl_id,
                                "kind": stair["kind"],
                                "start": stair["start"],
                                "angle": stair["angle"],
                                "width": stair["width"],
                                "turn": stair["turn"],
                                "preview": preview_only,
                            })

                        if not preview_only:
                            r_list_res = await run_tool(session, "bim_rooms_list", {"level": lvl_id})
                            created_rooms = r_list_res.get("rooms", [])
                            for idx, rm in enumerate(st["rooms"]):
                                if idx < len(created_rooms):
                                    r_guid = created_rooms[idx].get("GlobalId")
                                    if r_guid:
                                        await run_tool(session, "bim_room_set", {
                                            "guid": r_guid,
                                            "name": rm["name"],
                                            "number": rm["number"],
                                        })
                                if place_furniture and rm["kind"] in {"bedroom", "living", "dining", "kitchen", "bath", "office"}:
                                    await run_tool(session, "bim_furniture_add", {
                                        "level": lvl_id,
                                        "room": idx,
                                        "at": rm["center"],
                                        "kind": rm["kind"],
                                    })

                    for pipe_run in st.get("mep_runs", []):
                        await run_tool(session, "bim_mep_run_add", {
                            "level": lvl_id,
                            "system": pipe_run["system"],
                            "points": pipe_run["points"],
                            "diameter": pipe_run["diameter_mm"],
                            "preview": preview_only,
                        })

                    # Add Vastu supply/drainage paths as MEP runs on ground level (level 1)
                    if not preview_only and lvl_id == levels_by_elev.get(elevations[0], "Level 1"):
                        vastu_utils = plan.get("vastu_utilities", {})
                        if vastu_utils.get("enabled"):
                            for supply in vastu_utils.get("supply_paths", []):
                                await run_tool(session, "bim_mep_run_add", {
                                    "level": lvl_id,
                                    "system": supply["system"],
                                    "points": supply["points"],
                                    "diameter": supply["diameter_mm"],
                                    "preview": preview_only,
                                })
                            for drainage in vastu_utils.get("drainage_paths", []):
                                await run_tool(session, "bim_mep_run_add", {
                                    "level": lvl_id,
                                    "system": drainage["system"],
                                    "points": drainage["points"],
                                    "diameter": drainage["diameter_mm"],
                                    "preview": preview_only,
                                })

                    electrical = st.get("electrical", {})
                    devices_res = await run_tool(session, "bim_devices_add", {
                        "level": lvl_id,
                        "devices": electrical.get("devices", []),
                        "preview": preview_only,
                    })
                    created_devices = (
                        devices_res.get("devices")
                        or devices_res.get("created")
                        or devices_res.get("GlobalIds")
                        or devices_res.get("ids")
                        or []
                    )
                    device_ids: List[str] = []
                    for device in created_devices:
                        if isinstance(device, dict):
                            device_id = device.get("GlobalId") or device.get("id") or device.get("guid")
                        else:
                            device_id = str(device)
                        if device_id:
                            device_ids.append(device_id)
                    for circuit in electrical.get("circuits", []):
                        await run_tool(session, "bim_circuit_add", {
                            "level": lvl_id,
                            "name": circuit["name"],
                            "devices": device_ids,
                            "preview": preview_only,
                        })

                    for equipment in plan.get("equipment", []):
                        equipment_level = equipment.get("level_name")
                        equipment_args: Dict[str, Any] = {
                            "level": levels_by_elev.get(round(float(equipment["elevation_mm"])), equipment_level),
                            "at": equipment["at"],
                            "kind": equipment["kind"],
                            "preview": preview_only,
                        }
                        if "values" in equipment:
                            equipment_args["values"] = equipment["values"]
                        await run_tool(session, "bim_equipment_add", equipment_args)

                    terrace = plan.get("terrace")
                    if terrace:
                        t_elev = round(float(terrace["elevation_mm"]))
                        if levels_by_elev:
                            nearest_elev = min(levels_by_elev.keys(), key=lambda e: abs(e - t_elev))
                            t_lvl_id = levels_by_elev[nearest_elev]
                        else:
                            t_lvl_id = terrace["level_name"]
                        await run_tool(session, "bim_floor_add", {
                            "level": t_lvl_id,
                            "points": terrace["slab_polygon"],
                            "kind": "concrete",
                            "use": "slab",
                            "thickness": 150,
                            "preview": preview_only,
                        })
                        await run_tool(session, "bim_railing_add", {
                            "level": t_lvl_id,
                            "points": terrace["parapet_loop"],
                            "kind": "guard",
                            "height": terrace["parapet_height_mm"],
                            "preview": preview_only,
                        })

                    schedules = {}
                    problems = {}
                    if not preview_only:
                        for src in ("rooms", "walls", "doors", "windows", "floors"):
                            schedules[src] = await run_tool(session, "bim_schedule_read", {"source": src})
                        problems = await run_tool(session, "bim_problems_list", {})

                    failures = [e for e in log if not e.get("ok")]
                    result = {
                        "ok": len(failures) == 0,
                        "preview_only": preview_only,
                        "total_calls": len(log),
                        "failed_calls": len(failures),
                        "failures": failures,
                        "schedules": schedules,
                        "problems": problems,
                        "log": log,
                    }

                    if not preview_only and result["ok"] and run_dir:
                        try:
                            await self.capture_views(plan, run_dir, log)
                        except Exception as _cap_err:
                            log.append({"tool": "capture_views", "ok": False, "error": str(_cap_err)})
                        # Export plumbing/sanitary Vastu schedule
                        try:
                            csv_path = export_plumbing_sanitary_schedule(plan, run_dir)
                            if csv_path:
                                log.append({"tool": "export_schedule", "ok": True, "csv_path": csv_path})
                        except Exception as _csv_err:
                            log.append({"tool": "export_schedule", "ok": False, "error": str(_csv_err)})

                    return result

    def _name_lc(self, name: str) -> str:
        return (name or "").lower()

    def _name_matches(self, name: str, tokens: Tuple[str, ...]) -> bool:
        n = self._name_lc(name)
        return any(tk in n for tk in tokens)

    def _load_vfont(self, size: int, bold: bool = False) -> ImageFont.ImageFont:
        cands = ["arialbd.ttf" if bold else "arial.ttf", "arial.ttf", "segoeui.ttf", "calibri.ttf", "tahoma.ttf"]
        for cand in cands:
            try:
                return ImageFont.truetype(cand, size)
            except Exception:
                continue
        return ImageFont.load_default()

    def _view_transform(
        self, pts: List[Tuple[float, float]], W: int, H: int, pad: int, bottom_reserve: int = 70
    ) -> Tuple[float, float, float, float, float]:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        minx, maxx = min(xs), max(xs)
        miny, maxy = min(ys), max(ys)
        if maxx == minx:
            maxx = minx + 1000.0
        if maxy == miny:
            maxy = miny + 1000.0
        scale = min((W - 2 * pad) / (maxx - minx), (H - pad - bottom_reserve) / (maxy - miny))
        scale = max(scale, 0.1)
        return minx, maxx, miny, maxy, scale

    def _loop_points(self, first: Dict[str, Any], box: Dict[str, Any]) -> List[Tuple[float, float]]:
        slab = first.get("slab_polygon") or []
        loop = first.get("outer_wall_loop") or slab
        pts = [(float(p[0]), float(p[1])) for p in loop if isinstance(p, (list, tuple)) and len(p) >= 2]
        if not pts and box:
            pts = [
                (float(box.get("x0", 0)), float(box.get("y0", 0))),
                (float(box.get("x1", 0)), float(box.get("y0", 0))),
                (float(box.get("x1", 0)), float(box.get("y1", 0))),
                (float(box.get("x0", 0)), float(box.get("y1", 0))),
            ]
        return pts

    def _render_plan_fallback(self, plan: Dict[str, Any], path: str) -> None:
        W, H = 960, 740
        pad = 44
        PAPER = (250, 246, 238)
        GRID = (201, 191, 172)
        EXT_FILL = (180, 98, 64)
        EXT_OUT = (140, 62, 14)
        INT_FILL = (218, 208, 190)
        INT_OUT = (150, 136, 114)
        DIM = (72, 62, 52)
        TIMBER = (166, 124, 82)
        TIMBER_D = (132, 98, 64)
        INK = (55, 48, 40)
        MUTED = (100, 90, 80)

        img = Image.new("RGB", (W, H), PAPER)
        d = ImageDraw.Draw(img)
        ft = self._load_vfont(18, bold=True)
        fs = self._load_vfont(13)
        fs11 = self._load_vfont(10)
        fsdim = self._load_vfont(9)

        storeys = plan.get("storeys") or []
        first = storeys[0] if storeys else {}
        box = plan.get("buildable_box_mm") or {}
        pts = self._loop_points(first, box)
        minx, maxx, miny, maxy, scale = self._view_transform(pts, W, H, pad)

        def tx(x: float) -> int:
            return round(pad + (x - minx) * scale)

        def ty(y: float) -> int:
            return round(pad + (maxy - y) * scale)

        # Clean architectural drafting grid (1 m spacing)
        grid_step = 1000.0
        gx = math.ceil(minx / grid_step) * grid_step
        while gx <= maxx:
            px = tx(gx)
            if pad + 46 <= px <= W - pad:
                d.line([(px, pad + 46), (px, H - pad - 60)], fill=GRID, width=1)
            gx += grid_step
        gy = math.ceil(miny / grid_step) * grid_step
        while gy <= maxy:
            py = ty(gy)
            if pad + 46 <= py <= H - pad - 60:
                d.line([(pad, py), (W - pad, py)], fill=GRID, width=1)
            gy += grid_step

        # Title block — top
        d.rectangle([pad, 10, W - pad, 42], fill=(58, 52, 46), outline=(118, 108, 98))
        d.text((pad + 10, 14), "INDIA BIM — 2D FLOOR PLAN (drafting fallback)", fill=(250, 246, 238), font=ft)
        d.text((W - pad - 70, 14), "1:100 @ A4", fill=(180, 170, 158), font=fs11)

        plot = plan.get("plot_mm") or {}
        d.text((pad, 50), f"Plot {plot.get('width', 0)/1000:.2f}m x {plot.get('depth', 0)/1000:.2f}m  |  {len(storeys)} storey(s)", fill=(90, 80, 70), font=fs)

        # Plot slab
        if len(pts) >= 3:
            d.polygon([(tx(p[0]), ty(p[1])) for p in pts], fill=(230, 222, 206), outline=(150, 140, 122))

        # Outer walls — terracotta exterior
        loop_pts = [(float(p[0]), float(p[1])) for p in (first.get("outer_wall_loop") or []) if isinstance(p, (list, tuple)) and len(p) >= 2]
        for a, b in zip(loop_pts, loop_pts[1:] + loop_pts[:1]):
            d.line([(tx(a[0]), ty(a[1])), (tx(b[0]), ty(b[1]))], fill=EXT_OUT, width=8)
            d.line([(tx(a[0]), ty(a[1])), (tx(b[0]), ty(b[1]))], fill=EXT_FILL, width=4)

        # Interior walls — off-white
        for iw in first.get("interior_walls") or []:
            iw_pts = [(float(p[0]), float(p[1])) for p in iw.get("points", []) if isinstance(p, (list, tuple)) and len(p) >= 2]
            for a, b in zip(iw_pts, iw_pts[1:]):
                d.line([(tx(a[0]), ty(a[1])), (tx(b[0]), ty(b[1]))], fill=INT_OUT, width=5)
                d.line([(tx(a[0]), ty(a[1])), (tx(b[0]), ty(b[1]))], fill=INT_FILL, width=3)

        # Doors and windows — resolved via wall_tag / outer_edge
        loop_pts2 = loop_pts
        for op in first.get("openings") or []:
            seg = _segment_for_opening(op, first.get("interior_walls") or [], loop_pts2)
            if not seg:
                continue
            x0, y0, x1, y1 = seg
            dx, dy = x1 - x0, y1 - y0
            length = math.hypot(dx, dy)
            if length <= 0:
                continue
            ux, uy = dx / length, dy / length
            off = float(op.get("offset", 0) or 0)
            wid = float(op.get("width", 900) or 900)
            hgt = float(op.get("height", 2100) or 2100)
            kind = str(op.get("kind", "")).lower()
            half = wid / 2.0
            t0 = max((off - half) / length, 0.0)
            t1 = min((off + half) / length, 1.0)
            p0 = (tx(x0 + ux * t0 * length), ty(y0 + uy * t0 * length))
            p1 = (tx(x0 + ux * t1 * length), ty(y0 + uy * t1 * length))
            mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            lx, ly = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(lx, ly)
            nx, ny = (-ly / ln, lx / ln) if ln > 0 else (0.0, -1.0)
            side = 0
            for rm in first.get("rooms") or []:
                c = rm.get("center")
                if c and isinstance(c, (list, tuple)) and len(c) >= 2:
                    wx, wy = x0 + ux * off, y0 + uy * off
                    side += 1 if ((float(c[0]) - wx) * (-uy) + (float(c[1]) - wy) * ux) > 0 else -1
            if kind == "window":
                d.line([p0, p1], fill=(110, 160, 220), width=5)
                d.line([(mx - nx * 16, my - ny * 16), (mx + nx * 16, my + ny * 16)], fill=(110, 160, 220), width=2)
                d.text((mx + nx * 22, my + ny * 22 - 9), f"W {wid/1000:.2f}x{hgt/1000:.2f}m", fill=(70, 120, 180), font=fsdim)
            else:
                d.line([p0, p1], fill=(200, 110, 90), width=5)
                swing = 1 if side >= 0 else -1
                radius = max(24.0, min(wid, length) * scale * 0.9)
                a0 = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
                d.arc([p0[0] - radius, p0[1] - radius, p0[0] + radius, p0[1] + radius], a0, a0 + 90.0 * swing, fill=(200, 110, 90), width=3)
                d.text((mx + nx * 22, my + ny * 22 - 9), f"D {wid/1000:.2f}x{hgt/1000:.2f}m", fill=(170, 80, 70), font=fsdim)

        # Rooms — off-white fill with dimension block + timber furniture
        furn_kinds: Dict[str, Tuple[str, Tuple[float, float], Tuple[int, int, int]]] = {
            "bedroom": ("bed", (2200.0, 1600.0), TIMBER),
            "living": ("sofa", (2600.0, 900.0), (150, 140, 120)),
            "dining": ("table", (1300.0, 1300.0), TIMBER),
            "kitchen": ("counter", (2500.0, 620.0), (150, 140, 120)),
            "bath": ("fixtures", (560.0, 420.0), (190, 110, 100)),
            "office": ("desk", (1200.0, 650.0), TIMBER),
        }
        for rm in first.get("rooms") or []:
            c = rm.get("center")
            if c and isinstance(c, (list, tuple)) and len(c) >= 2:
                cx, cy = tx(c[0]), ty(c[1])
                area = float(rm.get("area_sqm") or 0.0)
                if area > 0:
                    side = math.sqrt(area * 1e6)
                    sp = side * scale * 0.42
                    d.rectangle([cx - sp, cy - sp, cx + sp, cy + sp], fill=(240, 232, 216), outline=(160, 148, 126))
                    d.text((cx + sp + 6, cy - 10), f"{side/1000:.2f}m x {side/1000:.2f}m", fill=DIM, font=fsdim)
                d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(180, 98, 64))
                d.text((cx + 9, cy - 8), f"{rm.get('number', '?')} {rm.get('name', 'Room')}", fill=INK, font=fs)
                d.text((cx + 9, cy + 8), f"{rm.get('area_sqm', '?')} m2", fill=MUTED, font=fsdim)
                kind = str(rm.get("kind", "")).lower()
                info = furn_kinds.get(kind)
                if info:
                    _, (fw, fh), fcol = info
                    fw_px = max(fw * scale * 0.5, 18.0)
                    fh_px = max(fh * scale * 0.5, 18.0)
                    d.rectangle([cx - fw_px / 2, cy - fh_px / 2, cx + fw_px / 2, cy + fh_px / 2], fill=fcol, outline=TIMBER_D)
                    d.text((cx - fw_px / 2 + 2, cy - fh_px / 2 + 2), info[0].upper()[:3], fill=(250, 246, 238), font=fsdim)

        # Vastu utilities — borewell, overhead tank, septic, supply/drainage paths, latrines
        vastu_utils = plan.get("vastu_utilities", {})
        if vastu_utils.get("enabled"):
            # Colors for utilities
            BW_COL = (30, 144, 255)      # Dodger blue - borewell
            OT_COL = (255, 165, 0)       # Orange - overhead tank
            ST_COL = (139, 69, 19)       # Saddle brown - septic tank
            SUP_COL = (30, 144, 255)     # Blue - supply
            DRN_COL = (139, 69, 19)      # Brown - drainage
            LAT_COL = (178, 34, 34)      # Firebrick - latrine
            PATH_DASH = (10, 5)          # Dash pattern

            def draw_dashed_line(draw: ImageDraw.ImageDraw, xy, fill, width=2):
                # Simple dashed line approximation
                x0, y0, x1, y1 = xy
                dx, dy = x1 - x0, y1 - y0
                dist = math.hypot(dx, dy)
                if dist == 0:
                    return
                steps = max(int(dist / 8), 1)
                for i in range(steps):
                    if i % 2 == 0:
                        t0 = i / steps
                        t1 = min((i + 1) / steps, 1.0)
                        sx = x0 + dx * t0
                        sy = y0 + dy * t0
                        ex = x0 + dx * t1
                        ey = y0 + dy * t1
                        draw.line([(sx, sy), (ex, ey)], fill=fill, width=width)

            # Borewell
            for u in vastu_utils.get("utilities", []):
                ux, uy = u.get("at", [0, 0])
                px, py = tx(ux), ty(uy)
                if u["type"] == "borewell":
                    d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=BW_COL, outline=(0, 90, 200), width=2)
                    d.text((px + 14, py - 8), "BW", fill=BW_COL, font=fsdim)
                    d.text((px + 14, py + 2), "Borewell", fill=INK, font=fsdim)
                elif u["type"] == "overhead_tank":
                    d.rectangle([px - 14, py - 10, px + 14, py + 10], fill=OT_COL, outline=(200, 120, 0), width=2)
                    d.text((px + 18, py - 8), "OT", fill=OT_COL, font=fsdim)
                    d.text((px + 18, py + 2), "O/H Tank", fill=INK, font=fsdim)
                elif u["type"] == "septic_tank":
                    d.rectangle([px - 12, py - 8, px + 12, py + 8], fill=ST_COL, outline=(100, 50, 10), width=2)
                    d.text((px + 16, py - 8), "ST", fill=ST_COL, font=fsdim)
                    d.text((px + 16, py + 2), "Septic", fill=INK, font=fsdim)

            # Supply paths (dashed blue)
            for sp in vastu_utils.get("supply_paths", []):
                pts = sp.get("points", [])
                for a, b in zip(pts, pts[1:]):
                    draw_dashed_line(d, (tx(a[0]), ty(a[1]), tx(b[0]), ty(b[1])), SUP_COL, width=2)

            # Drainage paths (dashed brown)
            for dp in vastu_utils.get("drainage_paths", []):
                pts = dp.get("points", [])
                for a, b in zip(pts, pts[1:]):
                    draw_dashed_line(d, (tx(a[0]), ty(a[1]), tx(b[0]), ty(b[1])), DRN_COL, width=2)

            # Latrines
            for lat in vastu_utils.get("latrines", []):
                lx, ly = lat.get("at", [0, 0])
                px, py = tx(lx), ty(ly)
                d.rectangle([px - 6, py - 6, px + 6, py + 6], fill=LAT_COL, outline=(130, 20, 20), width=1)
                d.text((px + 10, py - 6), "WC", fill=LAT_COL, font=fsdim)

        # Compass badge — top right
        cw, ch = 66, 22
        cx0, cy0 = W - pad - cw, pad + 8
        d.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + ch], radius=10, fill=(180, 98, 64), outline=(140, 62, 14))
        d.text((cx0 + cw / 2 - 10, cy0 + 2), "N  E  S  W  ↑", fill=(250, 246, 238), font=fs11)

        # Title block — bottom right
        d.rectangle([W - pad - 260, H - 56, W - pad, H - 18], fill=(58, 52, 46), outline=(118, 108, 98))
        d.text((W - pad - 252, H - 48), "INDIA BIM-AI", fill=(250, 246, 238), font=fs11)
        d.text((W - pad - 252, H - 33), f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Fallback 2D plan", fill=(180, 170, 158), font=fsdim)
        img.save(path, "PNG")

    def _render_view3d_fallback(self, plan: Dict[str, Any], path: str) -> None:
        W, H = 960, 740
        pad = 44
        PAPER = (250, 246, 238)
        GRID = (201, 191, 172)
        EXT_FILL = (180, 98, 64)
        EXT_OUT = (140, 62, 14)
        EXT_TOP = (205, 130, 90)
        INT_FILL = (218, 208, 190)
        INT_OUT = (150, 136, 114)
        DIM = (72, 62, 52)
        TIMBER = (166, 124, 82)
        TIMBER_D = (132, 98, 64)
        INK = (55, 48, 40)
        MUTED = (100, 90, 80)

        img = Image.new("RGB", (W, H), PAPER)
        d = ImageDraw.Draw(img)
        ft = self._load_vfont(18, bold=True)
        fs = self._load_vfont(13)
        fs11 = self._load_vfont(10)
        fsdim = self._load_vfont(9)

        storeys = plan.get("storeys") or []
        first = storeys[0] if storeys else {}
        box = plan.get("buildable_box_mm") or {}
        pts = self._loop_points(first, box)
        minx, maxx, miny, maxy, scale = self._view_transform(pts, W, H, pad, bottom_reserve=110)

        def tx(x: float) -> int:
            return round(pad + (x - minx) * scale)

        def ty(y: float) -> int:
            return round(pad + (maxy - y) * scale)

        ex, ey = 150, 130
        base_img = [(tx(p[0]), ty(p[1])) for p in pts]
        top_img = [(tx(p[0]) + ex, ty(p[1]) - ey) for p in pts]

        # Base drafting grid on floor footprint
        if len(pts) >= 3:
            grid_step = 1000.0
            gx = math.ceil(minx / grid_step) * grid_step
            while gx <= maxx:
                px = tx(gx)
                d.line([(px, ty(miny)), (px, ty(maxy))], fill=GRID, width=1)
                gx += grid_step
            gy = math.ceil(miny / grid_step) * grid_step
            while gy <= maxy:
                py = ty(gy)
                d.line([(tx(minx), py), (tx(maxx), py)], fill=GRID, width=1)
                gy += grid_step

        # Title block — top
        d.rectangle([pad, 10, W - pad, 42], fill=(58, 52, 46), outline=(118, 108, 98))
        d.text((pad + 10, 14), "INDIA BIM — 3D DOLLHOUSE / EXTERIOR (drafting fallback)", fill=(250, 246, 238), font=ft)
        d.text((W - pad - 70, 14), "Axonometric @ A4", fill=(180, 170, 158), font=fs11)

        plot = plan.get("plot_mm") or {}
        d.text((pad, 50), f"Plot {plot.get('width', 0)/1000:.2f}m x {plot.get('depth', 0)/1000:.2f}m  |  {len(storeys)} storey(s)", fill=(90, 80, 70), font=fs)

        if len(pts) >= 3:
            d.polygon(top_img, fill=(230, 222, 206), outline=(150, 140, 122))
            d.polygon(base_img, fill=(238, 230, 216), outline=(150, 140, 122))
            for a, b in zip(base_img, top_img):
                d.line([a, b], fill=(190, 180, 162), width=2)

        loop_pts = [(float(p[0]), float(p[1])) for p in (first.get("outer_wall_loop") or []) if isinstance(p, (list, tuple)) and len(p) >= 2]
        interior_walls = first.get("interior_walls") or []
        for a, b in zip(loop_pts, loop_pts[1:] + loop_pts[:1]):
            pa = (tx(a[0]), ty(a[1]))
            pb = (tx(b[0]), ty(b[1]))
            quad = [pa, pb, (pb[0] + ex, pb[1] - ey), (pa[0] + ex, pa[1] - ey)]
            d.polygon(quad, fill=EXT_TOP, outline=EXT_OUT)
            d.polygon([pa, pb, (pb[0] + ex, pb[1] - ey), (pa[0] + ex, pa[1] - ey)], fill=EXT_FILL)
            d.line([pa, pb], fill=EXT_OUT, width=3)

        for iw in interior_walls:
            iw_pts = [(float(p[0]), float(p[1])) for p in iw.get("points", []) if isinstance(p, (list, tuple)) and len(p) >= 2]
            for a, b in zip(iw_pts, iw_pts[1:]):
                pa = (tx(a[0]), ty(a[1]))
                pb = (tx(b[0]), ty(b[1]))
                qx, qy = int(ex * 0.6), int(ey * 0.6)
                quad = [pa, pb, (pb[0] + qx, pb[1] - qy), (pa[0] + qx, pa[1] - qy)]
                d.polygon(quad, fill=(230, 222, 206), outline=INT_OUT)
                d.polygon([pa, pb, (pb[0] + qx, pb[1] - qy), (pa[0] + qx, pa[1] - qy)], fill=INT_FILL)
                d.line([pa, pb], fill=INT_OUT, width=2)

        # Doors and windows on walls (base + extruded top edges)
        for op in first.get("openings") or []:
            seg = _segment_for_opening(op, interior_walls, loop_pts)
            if not seg:
                continue
            x0, y0, x1, y1 = seg
            dx, dy = x1 - x0, y1 - y0
            length = math.hypot(dx, dy)
            if length <= 0:
                continue
            ux, uy = dx / length, dy / length
            off = float(op.get("offset", 0) or 0)
            wid = float(op.get("width", 900) or 900)
            kind = str(op.get("kind", "")).lower()
            half = wid / 2.0
            t0 = max((off - half) / length, 0.0)
            t1 = min((off + half) / length, 1.0)
            p0 = (tx(x0 + ux * t0 * length), ty(y0 + uy * t0 * length))
            p1 = (tx(x0 + ux * t1 * length), ty(y0 + uy * t1 * length))
            p0t = (p0[0] + ex, p0[1] - ey)
            p1t = (p1[0] + ex, p1[1] - ey)
            col = (110, 160, 220) if kind == "window" else (200, 110, 90)
            d.line([p0, p1], fill=col, width=4)
            d.line([p0t, p1t], fill=(min(255, col[0] + 40), min(255, col[1] + 40), min(255, col[2] + 40)), width=2)
            d.line([p0, p0t], fill=col, width=1)
            d.line([p1, p1t], fill=col, width=1)
            mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            lx, ly = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(lx, ly)
            nx, ny = (-ly / ln, lx / ln) if ln > 0 else (0.0, -1.0)
            tag = "W" if kind == "window" else "D"
            d.text((mx + nx * 18, my + ny * 18 - 9), f"{tag} {wid/1000:.2f}m", fill=(70, 60, 50), font=fsdim)

        # Rooms: floor prisms with dimensions + starter furniture prisms
        furn_kinds: Dict[str, Tuple[str, Tuple[float, float], Tuple[int, int, int]]] = {
            "bedroom": ("bed", (2200.0, 1600.0), TIMBER),
            "living": ("sofa", (2600.0, 900.0), (150, 140, 120)),
            "dining": ("table", (1300.0, 1300.0), TIMBER),
            "kitchen": ("counter", (2500.0, 620.0), (150, 140, 120)),
            "bath": ("fixtures", (560.0, 420.0), (190, 110, 100)),
            "office": ("desk", (1200.0, 650.0), TIMBER),
        }
        for rm in first.get("rooms") or []:
            c = rm.get("center")
            if not (c and isinstance(c, (list, tuple)) and len(c) >= 2):
                continue
            cx, cy = tx(c[0]), ty(c[1])
            area = float(rm.get("area_sqm") or 0.0)
            kind = str(rm.get("kind", "")).lower()
            info = furn_kinds.get(kind)

            def prism(px: float, py: float, hw: float, hh: float, qx: int, qy: int, fill: Tuple[int, int, int], top: Tuple[int, int, int]) -> None:
                bl = (px - hw, py - hh)
                br = (px + hw, py - hh)
                tr = (px + hw, py + hh)
                tl = (px - hw, py + hh)
                base = [bl, br, tr, tl]
                top_poly = [(fx + qx, fy - qy) for (fx, fy) in base]
                d.polygon(top_poly, fill=top, outline=(150, 140, 122))
                d.polygon(base, fill=fill, outline=(150, 140, 122))
                d.line([bl, br], fill=(150, 140, 122), width=1)
                d.line([br, tr], fill=(150, 140, 122), width=1)
                d.line([tr, tl], fill=(150, 140, 122), width=1)
                d.line([tl, bl], fill=(150, 140, 122), width=1)
                for a, b in zip(base, top_poly):
                    d.line([a, b], fill=(190, 180, 162), width=1)

            if area > 0:
                side = math.sqrt(area * 1e6)
                sp = side * scale * 0.42
                prism(cx, cy, sp, sp, int(ex * 0.35), int(ey * 0.35), (240, 232, 216), (230, 222, 206))
                d.text((cx + sp + 6, cy - 10), f"{side/1000:.2f}m x {side/1000:.2f}m", fill=DIM, font=fsdim)
                d.text((cx + 9, cy - 8), f"{rm.get('number', '?')} {rm.get('name', 'Room')}", fill=INK, font=fs)
            if info:
                _, (fw, fh), fcol = info
                hw = max(fw * scale * 0.5, 18.0) / 2.0
                hh = max(fh * scale * 0.5, 18.0) / 2.0
                prism(cx, cy, hw, hh, int(ex * 0.55), int(ey * 0.55), fcol, (min(255, fcol[0] + 40), min(255, fcol[1] + 40), min(255, fcol[2] + 40)))
                d.text((cx - hw + 2, cy - hh + 2), info[0].upper()[:3], fill=(250, 246, 238), font=fsdim)

        # Compass badge — top right
        cw, ch = 66, 22
        cx0, cy0 = W - pad - cw, pad + 8
        d.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + ch], radius=10, fill=(180, 98, 64), outline=(140, 62, 14))
        d.text((cx0 + cw / 2 - 10, cy0 + 2), "N  E  S  W  ↑", fill=(250, 246, 238), font=fs11)

        # Title block — bottom right
        d.rectangle([W - pad - 260, H - 56, W - pad, H - 18], fill=(58, 52, 46), outline=(118, 108, 98))
        d.text((W - pad - 252, H - 48), "INDIA BIM-AI", fill=(250, 246, 238), font=fs11)
        d.text((W - pad - 252, H - 33), f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Fallback 3D massing", fill=(180, 170, 158), font=fsdim)
        img.save(path, "PNG")

    async def capture_views(
        self,
        plan: Dict[str, Any],
        run_dir: str,
        log: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Optional[str]]:
        """Capture plan_view.png + view_3d.png via MCP render/screenshot/view tools with PIL fallback."""
        os.makedirs(run_dir, exist_ok=True)
        plan_path = os.path.join(run_dir, "plan_view.png")
        view3d_path = os.path.join(run_dir, "view_3d.png")
        result: Dict[str, Optional[str]] = {"plan": None, "view_3d": None}

        tool_names: List[str] = []
        plan_ok: Optional[str] = None
        view_ok: Optional[str] = None
        try:
            async with httpx.AsyncClient(headers=self._headers, timeout=self._timeout) as client:
                async with streamable_http_client(self.endpoint, http_client=client) as (read, write):
                    async with ClientSession(read, write) as session:
                        await asyncio.wait_for(session.initialize(), timeout=20.0)
                        tools_res = await asyncio.wait_for(session.list_tools(), timeout=30.0)
                        tool_names = [getattr(t, "name", str(t)) for t in (getattr(tools_res, "tools", None) or [])]
                        print("[CadCraftAdapter] capture_views: all MCP tools:", tool_names)
                        render_like = [n for n in tool_names if self._name_matches(n, ("render", "screenshot", "capture", "snapshot", "view", "camera"))]
                        print("[CadCraftAdapter] capture_views: render/screenshot/capture/view/camera-like tools:", render_like)

                        plan_candidates = [
                            n for n in tool_names
                            if self._name_matches(n, ("render", "view", "screenshot", "capture", "snapshot", "export", "image"))
                            and self._name_matches(n, ("plan", "floor", "2d", "top", "ortho", "elevation"))
                        ]
                        view3d_candidates = [
                            n for n in tool_names
                            if self._name_matches(n, ("render", "view", "screenshot", "capture", "snapshot", "export", "image"))
                            and self._name_matches(n, ("3d", "three", "dollhouse", "persp", "exterior", "axon", "iso"))
                        ]
                        generic = [
                            n for n in tool_names
                            if self._name_matches(n, ("render", "screenshot", "capture", "snapshot"))
                            and n not in plan_candidates
                            and n not in view3d_candidates
                        ]

                        async def attempt(sess: ClientSession, candidates: List[str], target_path: str) -> Optional[str]:
                            for name in candidates:
                                variants = [
                                    {"output_path": target_path, "format": "png"},
                                    {"path": target_path, "format": "png"},
                                    {"file": target_path, "format": "png"},
                                    {"output": target_path, "format": "png"},
                                    {"output_path": target_path},
                                    {"path": target_path},
                                    {},
                                ]
                                for args in variants:
                                    try:
                                        res = await asyncio.wait_for(session.call_tool(name, args), timeout=60.0)
                                        parsed = self._extract_result(res)
                                        if log is not None:
                                            log.append({"tool": name, "capture": True, "args": args, "ok": parsed.get("ok", False), "result": parsed})
                                        if parsed.get("ok"):
                                            for key in ("path", "file", "filepath", "output_path", "output", "png", "image", "file_path"):
                                                v = parsed.get(key)
                                                if isinstance(v, str) and os.path.exists(v):
                                                    return v
                                            if os.path.exists(target_path):
                                                return target_path
                                    except Exception:
                                        continue
                            return None

                        if plan_candidates:
                            plan_ok = await attempt(session, plan_candidates, plan_path)
                        if not plan_ok and generic:
                            plan_ok = await attempt(session, generic, plan_path)
                        if view3d_candidates:
                            view_ok = await attempt(session, view3d_candidates, view3d_path)
                        if not view_ok and generic:
                            view_ok = await attempt(session, generic, view3d_path)
        except Exception:
            plan_ok = view_ok = None

        if not plan_ok:
            try:
                self._render_plan_fallback(plan, plan_path)
                if os.path.exists(plan_path):
                    plan_ok = plan_path
            except Exception:
                pass
        if not view_ok:
            try:
                self._render_view3d_fallback(plan, view3d_path)
                if os.path.exists(view3d_path):
                    view_ok = view3d_path
            except Exception:
                pass

        result["plan"] = plan_ok
        result["view_3d"] = view_ok
        return result
