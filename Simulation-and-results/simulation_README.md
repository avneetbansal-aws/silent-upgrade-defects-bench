# Synthetic simulation: acceptance vs semantic success

STATUS: synthetic. Not the pilot, not real LLM output.
Every probability is an assumed parameter (see simulation_parameters.json).
Setup: 30 scenarios (5-8 items each) over targets 1.22, 1.25, 1.26, 1.29, 1.32; 17 item types; 2000 replicates (1000 for the sweep).
Methods: M0 deterministic table converter; M1 one shot; M2 up to 3 rounds with dry-run feedback; M3 M2 plus generic status signal.
Known simplification: M0 treats EndpointSlice as non-convertible (rejected), so M0 shows zero silent defects by construction.
Reproduce: python3 -I simulation_script.py
