r"""
Swappable MCP Bridge Adapter for CadCraft Studio 0.12 / BimCraft.
Uses httpx + mcp.client.streamable_http. Never logs or prints Bearer tokens.
"""
import asyncio
import json
import os
from typing import Any, Dict, List, Optional

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

DEFAULT_ENDPOINT = "http://127.0.0.1:47615/mcp"


def resolve_token(override_token: Optional[str] = None) -> str:
    tok = (override_token or os.environ.get("CADCRAFT_MCP_TOKEN", "")).strip()
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    return tok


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
                    levels_by_elev = {}
                    for lv in desc.get("levels", []):
                        levels_by_elev[round(float(lv.get("elevation", 0)))] = lv.get("GlobalId") or lv.get("name")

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

                        await run_tool(session, "bim_walls_add", {
                            "level": lvl_id,
                            "points": st["outer_wall_loop"],
                            "closed": True,
                            "type": st["outer_wall_type"],
                            "preview": preview_only,
                        })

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
                                first = created_walls[0]
                                guid = first.get("GlobalId") if isinstance(first, dict) else str(first)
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
                            outer_edge_guids: Dict[str, str] = {}
                            w_list_res = await run_tool(session, "bim_walls_list", {"level": lvl_id})
                            bx0 = plan["buildable_box_mm"]["x0"]
                            by0 = plan["buildable_box_mm"]["y0"]
                            bx1 = plan["buildable_box_mm"]["x1"]
                            by1 = plan["buildable_box_mm"]["y1"]

                            for w in w_list_res.get("walls", []):
                                a = w.get("a", [0, 0])
                                b = w.get("b", [0, 0])
                                guid = w.get("GlobalId")
                                if not guid:
                                    continue
                                if abs(a[1] - by0) < 50 and abs(b[1] - by0) < 50:
                                    outer_edge_guids["SOUTH"] = guid
                                elif abs(a[1] - by1) < 50 and abs(b[1] - by1) < 50:
                                    outer_edge_guids["NORTH"] = guid
                                elif abs(a[0] - bx0) < 50 and abs(b[0] - bx0) < 50:
                                    outer_edge_guids["WEST"] = guid
                                elif abs(a[0] - bx1) < 50 and abs(b[0] - bx1) < 50:
                                    outer_edge_guids["EAST"] = guid

                            for op in st["openings"]:
                                target_wall = wall_tag_to_guid.get(op["wall_tag"]) if "wall_tag" in op else outer_edge_guids.get(op.get("outer_edge", ""))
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
                                        "at": rm["center"],
                                        "kind": rm["kind"],
                                    })

                    terrace = plan.get("terrace")
                    if terrace:
                        t_elev = round(float(terrace["elevation_mm"]))
                        t_lvl_id = levels_by_elev.get(t_elev, terrace["level_name"])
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
