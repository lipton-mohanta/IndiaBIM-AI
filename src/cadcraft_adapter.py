from pathlib import Path
r"""
Swappable MCP Bridge Adapter for CadCraft Studio 0.12 / BimCraft.
Uses httpx + mcp.client.streamable_http. Never logs or prints Bearer tokens.
"""
import asyncio
import json
import os
from typing import Any, Dict, List, Optional, Tuple

import httpx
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
                    return {
                        "ok": len(failures) == 0,
                        "preview_only": preview_only,
                        "total_calls": len(log),
                        "failed_calls": len(failures),
                        "failures": failures,
                        "schedules": schedules,
                        "problems": problems,
                        "log": log,
                    }
