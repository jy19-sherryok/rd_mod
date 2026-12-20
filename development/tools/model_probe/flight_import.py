"""Stage or import private fixed-wing WSD files. Never repack or install automatically."""

import argparse
import shutil
import time, sys, subprocess
from toolkit_client import Client, WORKSPACE, ROOT
from flight_sources import art
from flight_defs import PLANES, STORES

keys = [p for k in PLANES for p in (k, "LG" + k)] + list(STORES) + ["APRON"]
previous = [p for k in ("WZ8", "Y20", "GJ11AT", "GJ11LB") for p in (k, "LG" + k)]
mod = WORKSPACE / "mods/wz8_chi"


def stage():
    units = mod / "source/units"
    template = (units / "XJU9_WZ8_CHI.unit.wsd").read_text(encoding="utf8")
    assert "fa20c0de00000001" in template
    for i, k in enumerate(keys, 1):
        q = "XJU9_" + k + "_CHI"
        dst = units / (q + ".unit.wsd")
        if dst.exists():
            continue
        mesh = mod / "assets/meshes" / (q.lower() + ".fbx")
        if not mesh.exists():
            shutil.copyfile(mesh.with_name("xju9_wz8_chi.fbx"), mesh)
        data = (
            template.replace("XJU9_WZ8_CHI", q)
            .replace("xju9_wz8_chi.fbx", mesh.name)
            .replace("fa20c0de00000001", f"fa24c0de{i:08x}")
        )
        dst.write_text(data, encoding="utf8", newline="\n")


def run(names):
    c = Client()

    def gui(k, retries=3, **args):
        if "expected_revision" in c.schema("gui_" + k)["inputSchema"]["properties"]:
            args["expected_revision"] = c.call("gui_context")["structuredContent"][
                "context_revision"
            ]
        r = c.call("gui_" + k, args)
        v = r.get("structuredContent", r)
        error = str(v.get("error"))
        if retries and (
            "stale_context" in error
            or "Wait for the current GUI operation" in error
            or ("deadline" in error and v["error"].get("data", {}).get("data", {}).get("cancelled_before_dispatch"))
        ):
            time.sleep(1.3)
            return gui(k, retries - 1, **args)
        assert not v.get("error"), v
        return v

    def wait(d=0.45):
        time.sleep(d)
        for i in range(450):
            s = gui("status")
            if not any(
                s.get(a)
                for a in (
                    "busy",
                    "queued_operations",
                    "model_loading",
                    "model_import_pending",
                    "model_preparation_pending",
                    "workspace_opening",
                    "definition_saves_pending",
                    "foreground_result_pending",
                )
            ):
                return
            time.sleep(0.24)
        raise RuntimeError("timeout")

    wait()
    assert gui("context")["active_mod"] == "wz8_chi"
    for k in names:
        q = "XJU9_" + k + "_CHI"
        w = mod / f"source/units/{q}.unit.wsd"
        dest = mod / f"assets/meshes/{q.lower()}.fbx"
        path = art / "bridge" / (k + ".fbx")
        tex = (art / (k + "_paint.png")).read_bytes()
        print("START", k, flush=True)
        if (
            dest.exists()
            and tex in dest.read_bytes()
            and dest.stat().st_mtime > path.stat().st_mtime
        ):
            subprocess.run(
                [
                    sys.executable,
                    ROOT / "development/tools/model_probe/strip_pilots.py",
                    w,
                ],
                check=True,
            )
            continue
        (u,) = gui("units_list", query=q, limit=4)["items"]
        gui("unit_select", unit_index=u["unit_index"], object_id=u["object_id"])
        wait(0.72)
        v = gui("unit_inspect")
        assert v["name"] == u["name"]
        gui(
            "model_import_fbx",
            unit_index=u["unit_index"],
            object_id=v["object_id"],
            path=str(path),
            scope="whole_unit",
        )
        wait(1.3)
        for j in range(44):
            if (
                dest.exists()
                and tex in dest.read_bytes()
                and dest.stat().st_mtime > path.stat().st_mtime
            ):
                break
            time.sleep(0.5)
        else:
            raise ValueError(("check model import dialog", k))
        wait()
        subprocess.run(
            [sys.executable, ROOT / "development/tools/model_probe/strip_pilots.py", w],
            check=True,
        )
        assert f'@mesh "{dest.name}"' in w.read_text(encoding="utf8")
        print("OK", k, dest.stat().st_size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage",
        action="store_true",
        help="Create missing WSD, then reload the mod before import",
    )
    parser.add_argument("models", nargs="*")
    args = parser.parse_args()
    if args.stage:
        stage()
    else:
        if set(args.models) - set(keys + previous):
            parser.error("Unknown fixed wing")
        run(args.models or keys + previous)
