"""Autoroute crazyflie_2.1_plus.kicad_pcb with Freerouting, then pour GND and fill zones.

Run with KiCad's bundled python:
  route_pcb.py <project_dir> <freerouting.jar> <java> [passes]
"""
import os
import subprocess
import sys
import tempfile

import pcbnew

PROJ, JAR, JAVA = sys.argv[1:4]
PASSES = sys.argv[4] if len(sys.argv) > 4 else "40"
PCB = os.path.join(PROJ, "crazyflie_2.1_plus.kicad_pcb")
MM = pcbnew.FromMM

board = pcbnew.LoadBoard(PCB)
work = tempfile.mkdtemp(prefix="cf_route_")
dsn, ses = os.path.join(work, "board.dsn"), os.path.join(work, "board.ses")
assert pcbnew.ExportSpecctraDSN(board, dsn), "DSN export failed"

cmd = [JAVA,
       # no network: Freerouting's update check / analytics cannot connect
       "-DsocksProxyHost=127.0.0.1", "-DsocksProxyPort=9",
       "-jar", JAR, "-de", dsn, "-do", ses, "-mp", PASSES, "-mt", "1",
       "--gui.enabled=false", "--api_server.enabled=false",
       "--router.max_passes=" + PASSES, "--router.job_timeout=03:00:00",
       "--usage_and_diagnostic_data.disable_analytics=true"]
print(" ".join(cmd), flush=True)
r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=11500)
print(r.stdout[-3000:], r.stderr[-2000:], flush=True)
assert os.path.exists(ses), "Freerouting produced no session file"

board = pcbnew.LoadBoard(PCB)
assert pcbnew.ImportSpecctraSES(board, ses), "SES import failed"

# GND pours on the signal layers (In1 and In4 already are GND planes)
gnd = board.FindNet("GND")
plane = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.In1_Cu][0]
for layer in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetAssignedPriority(0)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.15))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.2))
    z.SetThermalReliefSpokeWidth(MM(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.Outline().Append(plane.Outline())
    board.Add(z)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print("routed and saved", PCB)
