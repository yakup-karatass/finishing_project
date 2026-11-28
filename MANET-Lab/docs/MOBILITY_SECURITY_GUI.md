# Mobility and security controls

Import the topology into the Simulation workspace, then select ns-3 and a
routing algorithm. Select a mobility model and enter the area dimensions.
Moving models take minimum and maximum speed. Random Waypoint also takes a
pause duration. Gauss–Markov displays its fixed simulator alpha of 0.85.

For Random or Greedy ETX routing, select Blackhole or Grayhole and check the
relay nodes that should drop transit packets. The list initially reflects the
malicious roles in the imported topology. The selection applies to the run
scenario. Enter a start and end time, or leave the end at Simulation end.
Grayhole exposes drop probability. AODV/OLSR support mobility and disable the
attack controls. Mock remains static. Synthetic stress traffic is unavailable.

The live map moves nodes according to the simulator snapshot. It draws
current HELLO links, briefly marks a fully lost neighbor pair with an amber
dotted line, and keeps the existing recent packet arrows. An orange border
marks active attack nodes. The experiment state and attack drops are operator
diagnostics.

Select a node to inspect speed, velocity and the installed custom routes.
The neighbor table shows trust, link stability, confidence, evidence age
and forwarding observation counts. Missing values show as N/A. The table
can be scrolled horizontally. Trust and stability reuse the local estimators.
Native routing tables are unavailable through the current snapshot contract.

The GUI uses the existing worker and snapshot signals. Operator attack
diagnostics are displayed directly from the snapshot and do not feed the
algorithm observation builder. The offscreen tests exercise configuration
serialization, telemetry display and topology rendering using controlled input.
