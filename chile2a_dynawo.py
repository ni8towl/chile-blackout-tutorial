"""
chile2a_dynawo.py: helper for the tutorial "Rebuild the Chilean blackout with free tools".
Same code and settings as the tested model (build_chile2a.py, gate 2 fixes), with the test switches removed.

PACW02: simplified two area Chile-like model, PowSyBl (network + load flow) and Dynawo (time simulation).

THIS IS NOT THE SYSTEM OPERATOR'S MODEL. It is a teaching model built only from published numbers:
  - island balance: Universidad de Chile study (R3) Table 4-1
  - inertia per area, generation trip blocks, AGS and UFLS amounts: CIGRE C2-12083 (R2) Tables 1, 4, 5, 6
  - corridor flow about 1,800 MW on the 2x500 kV line: R1, R2, R3, R4
Line and transformer impedances are typical values, chosen so the pre-event flows match the published flows.

Time base: simulation time 1.000 s = first 87L trip (15:15:41.394), the same offset CIGRE used.
Scenarios:
  actual     - the event as published: spurious generator and DER trips at their recorded times,
               UFLS amounts as they actually operated, 220 kV path opens at 1.566 s after the first trip.
  compliant  - grid code compliant: no spurious trips, UFLS design amounts. 220 kV opens at 1.566 s.
  pdce       - compliant, plus a separation scheme that opens the 220 kV path 230 ms after the first trip
               (the timing the independent study R3 simulated).
"""
import os, sys, contextlib, io


def _quiet_start():
    """Load PowSyBl once with its start up messages hidden (Java native access warnings, optional extras note).
    Purely cosmetic: they appear only on the first load and do not affect any result."""
    fd = os.dup(2); nul = os.open(os.devnull, os.O_WRONLY); os.dup2(nul, 2)
    try:
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            import logging; logging.disable(logging.CRITICAL)
            import pypowsybl as _pp
            _pp.loadflow.run_ac(_pp.network.create_ieee14())
            logging.disable(logging.NOTSET)
    finally:
        os.dup2(fd, 2); os.close(nul); os.close(fd)


_quiet_start()
import os, sys, shutil, subprocess, json
import pandas as pd
import pypowsybl as pp
import pypowsybl.network as pn

HERE = os.path.dirname(os.path.abspath(__file__))
DYN = os.path.join(HERE, 'dynawo', 'dynawo.sh')   # where you unpacked Dynawo
IIDM_V = '1.4'   # Dynawo 1.7.0 reads IIDM up to 1.4 in this release
T0 = 1.0          # simulation time of the first trip
F = 50.0

# ---------------- published inputs ----------------
LOAD_N, LOAD_S = 2935.0, 8131.0                    # R3 Table 4-1
TRANSFER = 1800.0 + 314.0                          # R3: 2x900.2 MW on 500 kV, 314 MW from Punta Colorada south
LOSS_S = TRANSFER - (LOAD_S - 6369.0)              # south network losses implied by R3 (flows in minus island balance)
GEN_S_CONV, GEN_S_IBR, GEN_S_PMGD = 2777.0, 1596.0, 1996.0   # R3 Table 4-1 (centre-south)
GEN_N_CONV = 523.0                                  # R3 Table 4-1
INERTIA_N, INERTIA_S = 11.72, 22.46                 # GVAs, R3 Table 4-1 (R2: 11.7 and 22.5)
H = 5.0                                             # all machines: SNom = GVAs*1000/H

# R2 Table 4: centre-south generation disconnections (block, MW, GVAs, seconds after first trip)
S_BLOCKS = [('A', 31, 0.18, 0.101), ('B', 22, 0.49, 1.609), ('C', 4.8, 0.03, 2.418), ('D', 301, 3.79, 2.82),
            ('E', 108, 0.69, 4.105), ('F', 165, 1.49, 4.287), ('G', 101, 2.28, 4.603)]
# R2 Table 4: unidentified disconnections (modelled by CIGRE as DER), MW and seconds after first trip
S_DER_TRIPS = [('U1', 244, 2.000), ('U2', 158, 2.820), ('U3', 84, 4.105)]
# R2 Table 5 (AGS, north): Hz setting, MW, GVAs
AGS = [(51.3, 266.4, 0.0), (51.4, 262.8, 4.7), (51.5, 141.7, 2.9)]
# R2 Tables 5 and 6: UFLS and Defense Plan UFLS (Hz, actual MW, grid code MW). df/dt conditions are not modelled.
UFLS = [(49.5, 1003.6, 752.6),   # DP-UFLS steps 1 to 3 (49.5 Hz with df/dt -0.9/-1.2/-1.9 Hz/s), merged
        (49.0, 362.2, 443.7), (48.9, 149.2, 200.9), (48.8, 312.9, 443.7),
        (48.7, 182.9, 200.9), (48.5, 173.5, 200.9), (48.3, 198.8, 200.9)]
RES_UP_S, RES_UP_N = 267.99, 161.22
# gate 2 fixes (FIX=1): north voltage support and a staircase for renewable active power control (APC) in the north.
# Assumptions: SVC +/-300 Mvar; APC total 1,920 MW (R3: about 1,922 MW of APC reduction in its compliant runs) in 8 steps
# from 50.3 Hz up in 0.2 Hz steps, 0.2 s delay each. Thresholds and delay are not published.
FIX = True
SVC_MVAR = 300.0
USE_SVC = False   # tested: an ideal SVC made the swing period less stable
USE_APC = True
APC_N, APC_MW, APC_F0, APC_DF, APC_LAG = 8, 240.0, 50.3, 0.2, 0.2                 # R3 Table 4-1, conventional, 10 s
T_SPLIT_ACTUAL = 1.566                              # R2, R3, R4
T_SPLIT_PDCE = 0.230                                # R3 chapter 7.2

# ---------------- typical electrical data (tuned to published flows) ----------------
L500_KM, L220_KM = 200.0, 290.0


def build_network(ibr_n):
    n = pn.create_empty('chile2a')
    n.create_substations(id=['SN', 'SS'], country=['CL', 'CL'])
    n.create_voltage_levels(id=['N500', 'N220', 'S500', 'S220'], substation_id=['SN', 'SN', 'SS', 'SS'],
                            topology_kind=['BUS_BREAKER'] * 4, nominal_v=[500, 220, 500, 220],
                            high_voltage_limit=[550, 245, 550, 245], low_voltage_limit=[450, 198, 450, 198])
    n.create_buses(id=['BN5', 'BN2', 'BS5', 'BS2'], voltage_level_id=['N500', 'N220', 'S500', 'S220'])
    # 2x500 kV double circuit (Nueva Maitencillo - Nueva Pan de Azucar) and 2x220 kV path (equivalent)
    n.create_lines(id=['L500_1', 'L500_2', 'L220_1', 'L220_2'],
                   voltage_level1_id=['N500', 'N500', 'N220', 'N220'], bus1_id=['BN5', 'BN5', 'BN2', 'BN2'],
                   voltage_level2_id=['S500', 'S500', 'S220', 'S220'], bus2_id=['BS5', 'BS5', 'BS2', 'BS2'],
                   r=[0.025 * L500_KM] * 2 + [0.08 * L220_KM] * 2, x=[0.33 * L500_KM] * 2 + [0.40 * L220_KM] * 2,
                   g1=[0] * 4, g2=[0] * 4,
                   b1=[2.0e-6 * L500_KM] * 2 + [1.4e-6 * L220_KM] * 2, b2=[2.0e-6 * L500_KM] * 2 + [1.4e-6 * L220_KM] * 2)
    # numerical tie only: keeps Dynawo's network in one piece after the split (Dynawo keeps a single subnetwork).
    # x = 1e6 ohm at 220 kV carries at most about 0.05 MW, so it has no electrical effect.
    n.create_lines(id=['TIE_NUM'], voltage_level1_id=['N220'], bus1_id=['BN2'], voltage_level2_id=['S220'], bus2_id=['BS2'],
                   r=[0.0], x=[1.0e6], g1=[0], g2=[0], b1=[0], b2=[0])
    for side, s in (('N', 'SN'), ('S', 'SS')):
        x2 = 0.12 * 220 ** 2 / 3000.0
        n.create_2_windings_transformers(id='T' + side, voltage_level1_id=side + '500', bus1_id='B' + side + '5',
                                         voltage_level2_id=side + '220', bus2_id='B' + side + '2',
                                         rated_u1=500, rated_u2=220, rated_s=3000, r=0.003 * 220 ** 2 / 3000, x=x2, g=0, b=0)
    # loads (power factor 0.98)
    n.create_loads(id=['LOAD_N', 'LOAD_S'], voltage_level_id=['N220', 'S220'], bus_id=['BN2', 'BS2'],
                   p0=[LOAD_N, LOAD_S], q0=[LOAD_N * 0.2, LOAD_S * 0.2])
    gens = []   # (id, vl, bus, P, Pmax, regulating, SNom)
    # north synchronous units: AGS step 2 and 3 units and the rest
    rest_n_p = GEN_N_CONV - AGS[1][1] - AGS[2][1]
    rest_n_gvas = INERTIA_N - AGS[1][2] - AGS[2][2]
    gens += [('SN_A2', 'N220', 'BN2', AGS[1][1], AGS[1][2] * 1000 / H, True),
             ('SN_A3', 'N220', 'BN2', AGS[2][1], AGS[2][2] * 1000 / H, True),
             ('SN_R', 'N220', 'BN2', rest_n_p, rest_n_gvas * 1000 / H, True)]
    # north inverter based: AGS step 1 and the rest
    ibr = [('IBR_NA1', 'N220', 'BN2', AGS[0][1])]
    if FIX and USE_APC:
        ibr.append(('IBR_N', 'N220', 'BN2', ibr_n - APC_N * APC_MW))
        ibr += [(f'APC_{k}', 'N220', 'BN2', APC_MW) for k in range(APC_N)]
    else:
        ibr.append(('IBR_N', 'N220', 'BN2', ibr_n))
    # south synchronous blocks and the rest (slack)
    s_rest_p = GEN_S_CONV - sum(b[1] for b in S_BLOCKS)
    s_rest_gvas = INERTIA_S - sum(b[2] for b in S_BLOCKS)
    for b, p, g, _ in S_BLOCKS:
        gens.append(('SS_' + b, 'S220', 'BS2', p, max(g * 1000 / H, p / 0.9), True))
    gens.append(('SS_R', 'S220', 'BS2', s_rest_p, s_rest_gvas * 1000 / H, True))
    # south inverter based (transmission IBR + PMGD), with the unidentified trips as separate blocks
    der_trip = sum(d[1] for d in S_DER_TRIPS)
    for d, p, _ in S_DER_TRIPS:
        ibr.append(('DER_' + d, 'S220', 'BS2', p))
    ibr.append(('IBR_S', 'S220', 'BS2', GEN_S_IBR + GEN_S_PMGD - der_trip))
    n.create_loads(id=[i[0] for i in ibr], voltage_level_id=[i[1] for i in ibr], bus_id=[i[2] for i in ibr],
                   p0=[-i[3] for i in ibr], q0=[0.0] * len(ibr))
    n.create_loads(id=['LOSS_S'], voltage_level_id=['S220'], bus_id=['BS2'], p0=[LOSS_S], q0=[0.0])
    if FIX and USE_SVC:
        # north voltage support: a static var compensator, size assumed (R4 mentions an SVC in a northern mining network)
        b = SVC_MVAR * 1e6 / (220e3 ** 2)
        n.create_static_var_compensators(id=['SVC_N'], voltage_level_id=['N220'], bus_id=['BN2'], b_min=[-b], b_max=[b],
                                         regulation_mode=['REACTIVE_POWER'], target_v=[222.0], target_q=[0.0])
        n.update_static_var_compensators(id='SVC_N', regulation_mode='REACTIVE_POWER', regulating=False)  # older IIDM needs a mode
    df = pd.DataFrame(gens, columns=['id', 'voltage_level_id', 'bus_id', 'target_p', 'rated_s', 'voltage_regulator_on'])
    df['min_p'] = 0.0
    df['max_p'] = df['rated_s']
    df['target_v'] = [222.0 if r else float('nan') for r in df['voltage_regulator_on']]
    df['target_q'] = 0.0
    n.create_generators(df.set_index('id'))
    n.create_minmax_reactive_limits(pd.DataFrame({'id': df['id'], 'min_q': -0.5 * df['rated_s'], 'max_q': 0.6 * df['rated_s']}).set_index('id'))
    return n, df


def run_lf(n):
    p = pp.loadflow.Parameters(distributed_slack=False, provider_parameters={'slackBusSelectionMode': 'NAME', 'slackBusesIds': 'S220_0', 'referenceBusSelectionMode': 'FIRST_SLACK'})
    return pp.loadflow.run_ac(n, parameters=p)


def calibrate():
    """North IBR set so that the south (slack) machine stays at its R3 dispatch: the island balance then matches R3."""
    ibr_n = 4500.0
    for _ in range(20):
        n, df = build_network(ibr_n)
        r = run_lf(n)
        err = r[0].slack_bus_results[0].active_power_mismatch
        if abs(err) < 0.2:
            break
        ibr_n += err
    return n, df, ibr_n, r


def flows(n):
    l = n.get_lines()
    return {k: round(float(l.loc[k, 'p1']), 1) for k in l.index}


# ---------------- Dynawo files ----------------
def par_sync(sid, snom, pmax_mw, unom_hv=220):
    return f'''  <set id="{sid}">
    <par type="INT" name="generator_ExcitationPu" value="1"/>
    <par type="BOOL" name="generator_UseApproximation" value="true"/>
    <par type="DOUBLE" name="generator_md" value="0.215"/><par type="DOUBLE" name="generator_mq" value="0.215"/>
    <par type="DOUBLE" name="generator_nd" value="6.995"/><par type="DOUBLE" name="generator_nq" value="6.995"/>
    <par type="DOUBLE" name="generator_MdPuEfd" value="0"/><par type="DOUBLE" name="generator_DPu" value="0"/>
    <par type="DOUBLE" name="generator_H" value="{H}"/>
    <par type="DOUBLE" name="generator_RaPu" value="0.0028"/><par type="DOUBLE" name="generator_XlPu" value="0.202"/>
    <par type="DOUBLE" name="generator_XdPu" value="2.22"/><par type="DOUBLE" name="generator_XpdPu" value="0.384"/>
    <par type="DOUBLE" name="generator_XppdPu" value="0.264"/><par type="DOUBLE" name="generator_Tpd0" value="8.094"/>
    <par type="DOUBLE" name="generator_Tppd0" value="0.08"/><par type="DOUBLE" name="generator_XqPu" value="2.22"/>
    <par type="DOUBLE" name="generator_XpqPu" value="0.393"/><par type="DOUBLE" name="generator_XppqPu" value="0.262"/>
    <par type="DOUBLE" name="generator_Tpq0" value="1.572"/><par type="DOUBLE" name="generator_Tppq0" value="0.084"/>
    <par type="DOUBLE" name="generator_UNom" value="20"/>
    <par type="DOUBLE" name="generator_SNom" value="{snom:.3f}"/>
    <par type="DOUBLE" name="generator_PNomTurb" value="{snom*0.9:.3f}"/><par type="DOUBLE" name="generator_PNomAlt" value="{snom*0.9:.3f}"/>
    <par type="DOUBLE" name="generator_SnTfo" value="{snom:.3f}"/>
    <par type="DOUBLE" name="generator_UNomHV" value="{unom_hv}"/><par type="DOUBLE" name="generator_UNomLV" value="20"/>
    <par type="DOUBLE" name="generator_UBaseHV" value="{unom_hv}"/><par type="DOUBLE" name="generator_UBaseLV" value="20"/>
    <par type="DOUBLE" name="generator_RTfPu" value="0.0"/><par type="DOUBLE" name="generator_XTfPu" value="0.1"/>
    <par type="DOUBLE" name="voltageRegulator_LagEfdMax" value="0"/><par type="DOUBLE" name="voltageRegulator_LagEfdMin" value="0"/>
    <par type="DOUBLE" name="voltageRegulator_EfdMinPu" value="-5"/><par type="DOUBLE" name="voltageRegulator_EfdMaxPu" value="5"/>
    <par type="DOUBLE" name="voltageRegulator_UsRefMinPu" value="0.8"/><par type="DOUBLE" name="voltageRegulator_UsRefMaxPu" value="1.2"/>
    <par type="DOUBLE" name="voltageRegulator_Gain" value="20"/>
    <par type="DOUBLE" name="governor_KGover" value="{20.0 if pmax_mw > 0 else 0.0}"/>
    <par type="DOUBLE" name="governor_PMin" value="0"/>
    <par type="DOUBLE" name="governor_PMax" value="{pmax_mw:.3f}"/>
    <par type="DOUBLE" name="governor_PNom" value="{snom*0.9:.3f}"/>
    <reference name="generator_P0Pu" origData="IIDM" origName="p_pu" type="DOUBLE"/>
    <reference name="generator_Q0Pu" origData="IIDM" origName="q_pu" type="DOUBLE"/>
    <reference name="generator_U0Pu" origData="IIDM" origName="v_pu" type="DOUBLE"/>
    <reference name="generator_UPhase0" origData="IIDM" origName="angle_pu" type="DOUBLE"/>
  </set>
'''


def par_pq(sid, pmw):
    return f'''  <set id="{sid}">
    <par type="DOUBLE" name="generator_PMin" value="0"/>
    <par type="DOUBLE" name="generator_PMax" value="{pmw*1.2:.3f}"/>
    <par type="DOUBLE" name="generator_PNom" value="{pmw:.3f}"/>
    <par type="DOUBLE" name="generator_AlphaPuPNom" value="0"/>
    <reference name="generator_P0Pu" origData="IIDM" origName="p_pu" type="DOUBLE"/>
    <reference name="generator_Q0Pu" origData="IIDM" origName="q_pu" type="DOUBLE"/>
    <reference name="generator_U0Pu" origData="IIDM" origName="v_pu" type="DOUBLE"/>
    <reference name="generator_UPhase0" origData="IIDM" origName="angle_pu" type="DOUBLE"/>
  </set>
'''


COMMON_PAR = '''  <set id="Network">
    <par type="DOUBLE" name="capacitor_no_reclosing_delay" value="300"/>
    <par type="DOUBLE" name="dangling_line_currentLimit_maxTimeOperation" value="90"/>
    <par type="DOUBLE" name="line_currentLimit_maxTimeOperation" value="90"/>
    <par type="DOUBLE" name="load_Tp" value="90"/><par type="DOUBLE" name="load_Tq" value="90"/>
    <par type="DOUBLE" name="load_alpha" value="1"/><par type="DOUBLE" name="load_alphaLong" value="0"/>
    <par type="DOUBLE" name="load_beta" value="2"/><par type="DOUBLE" name="load_betaLong" value="0"/>
    <par type="BOOL" name="load_isControllable" value="false"/><par type="BOOL" name="load_isRestorative" value="false"/>
    <par type="DOUBLE" name="load_zPMax" value="100"/><par type="DOUBLE" name="load_zQMax" value="100"/>
    <par type="DOUBLE" name="reactance_no_reclosing_delay" value="0"/>
    <par type="DOUBLE" name="transformer_currentLimit_maxTimeOperation" value="90"/>
    <par type="DOUBLE" name="transformer_t1st_HT" value="60"/><par type="DOUBLE" name="transformer_t1st_THT" value="30"/>
    <par type="DOUBLE" name="transformer_tNext_HT" value="10"/><par type="DOUBLE" name="transformer_tNext_THT" value="10"/>
    <par type="DOUBLE" name="transformer_tolV" value="0.015"/>
  </set>
  <set id="Load">
    <par type="DOUBLE" name="load_alpha" value="{LOAD_ALPHA}"/>
    <par type="DOUBLE" name="load_beta" value="2"/>
    <reference type="DOUBLE" name="load_P0Pu" origData="IIDM" origName="p_pu"/>
    <reference type="DOUBLE" name="load_Q0Pu" origData="IIDM" origName="q_pu"/>
    <reference type="DOUBLE" name="load_U0Pu" origData="IIDM" origName="v_pu"/>
    <reference type="DOUBLE" name="load_UPhase0" origData="IIDM" origName="angle_pu"/>
  </set>
  <set id="IBRload">
    <par type="DOUBLE" name="load_alpha" value="1"/>
    <par type="DOUBLE" name="load_beta" value="2"/>
    <reference type="DOUBLE" name="load_P0Pu" origData="IIDM" origName="p_pu"/>
    <reference type="DOUBLE" name="load_Q0Pu" origData="IIDM" origName="q_pu"/>
    <reference type="DOUBLE" name="load_U0Pu" origData="IIDM" origName="v_pu"/>
    <reference type="DOUBLE" name="load_UPhase0" origData="IIDM" origName="angle_pu"/>
  </set>
  <set id="Loss">
    <par type="DOUBLE" name="load_alpha" value="2"/>
    <par type="DOUBLE" name="load_beta" value="2"/>
    <reference type="DOUBLE" name="load_P0Pu" origData="IIDM" origName="p_pu"/>
    <reference type="DOUBLE" name="load_Q0Pu" origData="IIDM" origName="q_pu"/>
    <reference type="DOUBLE" name="load_U0Pu" origData="IIDM" origName="v_pu"/>
    <reference type="DOUBLE" name="load_UPhase0" origData="IIDM" origName="angle_pu"/>
  </set>
  <set id="OmegaRef">
    <par type="INT" name="nbGen" value="{NG}"/>
{WEIGHTS}
  </set>
  <set id="One"><par type="DOUBLE" name="setPoint_Value0" value="1"/></set>
  <set id="IDA">
    <par type="INT" name="order" value="2"/>
    <par type="DOUBLE" name="initStep" value="0.000001"/>
    <par type="DOUBLE" name="minStep" value="{MINSTEP}"/>
    <par type="DOUBLE" name="maxStep" value="0.01"/>
    <par type="DOUBLE" name="absAccuracy" value="{ACC}"/>
    <par type="DOUBLE" name="relAccuracy" value="{ACC}"/>
{ALGPAR}  </set>
'''


def write_case(case, n, df):
    d = os.path.join(HERE, 'runs', case)
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    n.save(os.path.join(d, 'chile2a.iidm'), format='XIIDM', parameters={'iidm.export.xml.version': IIDM_V, 'iidm.export.xml.iidm-version-incompatibility-behavior': 'LOG_ERROR'})
    if not os.path.exists(os.path.join(d, 'chile2a.iidm')):
        os.rename(os.path.join(d, 'chile2a.xiidm'), os.path.join(d, 'chile2a.iidm'))
    p_ = os.path.join(d, 'chile2a.iidm'); t_ = open(p_).read()
    import re as _re
    t_ = _re.sub(r'sourceFormat="[^"]*"', 'sourceFormat="pypowsybl"', t_, count=1)
    if 'sourceFormat=' not in t_:
        t_ = t_.replace('<iidm:network ', '<iidm:network sourceFormat="pypowsybl" ', 1)
    open(p_, 'w').write(t_)
    sync = [r for r in df.itertuples() if r.voltage_regulator_on]
    pq = [r for r in df.itertuples() if not r.voltage_regulator_on]
    par, dyd, events = [], [], []
    for r in sync:
        if r.id == 'SS_R':
            pmax = r.target_p + RES_UP_S
        elif r.id == 'SN_R':
            pmax = r.target_p + RES_UP_N
        else:
            pmax = r.target_p   # no reserve on the other units
        par.append(par_sync('P_' + r.id, r.rated_s, pmax))
        dyd.append(f'  <dyn:blackBoxModel id="{r.id}" lib="GeneratorSynchronousFourWindingsProportionalRegulations" parFile="chile2a.par" parId="P_{r.id}" staticId="{r.id}"/>')
    loads = n.get_loads()
    for lid, row in loads.iterrows():
        pid = 'Load' if lid in ('LOAD_N', 'LOAD_S') else ('Loss' if lid == 'LOSS_S' else 'IBRload')
        bus = 'BN2' if row['voltage_level_id'].startswith('N') else 'BS2'
        dyd.append(f'  <dyn:blackBoxModel id="{lid}" lib="LoadAlphaBeta" parFile="chile2a.par" parId="{pid}" staticId="{lid}"/>')
        dyd.append(f'  <dyn:connect id1="{lid}" var1="load_terminal" id2="NETWORK" var2="{bus}_ACPIN"/>')
    if FIX and USE_SVC:
        dyd.append('  <dyn:blackBoxModel id="SVC_N" lib="StaticVarCompensatorPV" parFile="chile2a.par" parId="SVC_N" staticId="SVC_N"/>')
        dyd.append('  <dyn:connect id1="SVC_N" var1="SVarC_terminal" id2="NETWORK" var2="BN2_ACPIN"/>')
        dyd.append('  <dyn:blackBoxModel id="UREF_N" lib="SetPoint" parFile="chile2a.par" parId="UREF_N"/>')
        dyd.append('  <dyn:connect id1="UREF_N" var1="setPoint_setPoint_value" id2="SVC_N" var2="SVarC_URefPu"/>')
        bpu = SVC_MVAR / 100.0
        vb = float(n.get_buses().loc['N220_0', 'v_mag']) / 220.0
        par.append(f'  <set id="SVC_N"><par type="DOUBLE" name="SVarC_BMaxPu" value="{bpu}"/><par type="DOUBLE" name="SVarC_BMinPu" value="{-bpu}"/>'
                   f'<par type="DOUBLE" name="SVarC_BShuntPu" value="0"/><par type="DOUBLE" name="SVarC_URef0Pu" value="{vb:.6f}"/>'
                   '<reference type="DOUBLE" name="SVarC_P0Pu" origData="IIDM" origName="p_pu"/><reference type="DOUBLE" name="SVarC_Q0Pu" origData="IIDM" origName="q_pu"/>'
                   '<reference type="DOUBLE" name="SVarC_U0Pu" origData="IIDM" origName="v_pu"/><reference type="DOUBLE" name="SVarC_UPhase0" origData="IIDM" origName="angle_pu"/></set>\n')
        par.append(f'  <set id="UREF_N"><par type="DOUBLE" name="setPoint_Value0" value="{vb:.6f}"/></set>\n')
    if FIX and USE_APC:
        for k in range(APC_N):
            hz = APC_F0 + k * APC_DF
            par.append(f'  <set id="APCP_{k}"><par type="DOUBLE" name="speedProtection_OmegaMinPu" value="0.5"/>'
                       f'<par type="DOUBLE" name="speedProtection_OmegaMaxPu" value="{hz/F:.5f}"/>'
                       f'<par type="DOUBLE" name="speedProtection_tLagAction" value="{APC_LAG}"/></set>\n')
            dyd.append(f'  <dyn:blackBoxModel id="APCP_{k}" lib="SpeedProtection" parFile="chile2a.par" parId="APCP_{k}"/>')
            dyd.append(f'  <dyn:connect id1="APCP_{k}" var1="speedProtection_omegaMonitoredPu" id2="SN_R" var2="generator_omegaPu_value"/>')
            dyd.append(f'  <dyn:connect id1="APCP_{k}" var1="speedProtection_switchOffSignal" id2="APC_{k}" var2="load_switchOffSignal2"/>')
    # omega reference
    weights = []
    dyd.append('  <dyn:blackBoxModel id="OMEGA_REF" lib="DYNModelOmegaRef" parFile="chile2a.par" parId="OmegaRef"/>')
    for i, r in enumerate(sync):
        weights.append(f'    <par type="DOUBLE" name="weight_gen_{i}" value="{r.rated_s * H:.3f}"/>')
        dyd += [f'  <dyn:connect id1="OMEGA_REF" var1="omega_grp_{i}" id2="{r.id}" var2="generator_omegaPu"/>',
                f'  <dyn:connect id1="OMEGA_REF" var1="omegaRef_grp_{i}" id2="{r.id}" var2="generator_omegaRefPu"/>',
                f'  <dyn:connect id1="OMEGA_REF" var1="numcc_node_{i}" id2="NETWORK" var2="{r.bus_id}_numcc"/>',
                f'  <dyn:connect id1="OMEGA_REF" var1="running_grp_{i}" id2="{r.id}" var2="generator_running"/>',
                f'  <dyn:connect id1="{r.id}" var1="generator_terminal" id2="NETWORK" var2="{r.bus_id}_ACPIN"/>']
    # events: first trip of both 500 kV circuits
    def ev_line(eid, line, t):
        par.append(f'  <set id="E_{eid}"><par type="DOUBLE" name="event_tEvent" value="{t:.4f}"/>'
                   f'<par type="BOOL" name="event_disconnectOrigin" value="true"/><par type="BOOL" name="event_disconnectExtremity" value="true"/></set>\n')
        dyd.append(f'  <dyn:blackBoxModel id="{eid}" lib="EventQuadripoleDisconnection" parFile="chile2a.par" parId="E_{eid}"/>')
        dyd.append(f'  <dyn:connect id1="{eid}" var1="event_state1_value" id2="NETWORK" var2="{line}_state_value"/>')
    def ev_gen(eid, gen, t):
        par.append(f'  <set id="E_{eid}"><par type="DOUBLE" name="event_tEvent" value="{t:.4f}"/><par type="BOOL" name="event_stateEvent1" value="true"/></set>\n')
        dyd.append(f'  <dyn:blackBoxModel id="{eid}" lib="EventSetPointBoolean" parFile="chile2a.par" parId="E_{eid}"/>')
        pre = 'load' if gen.startswith(('DER_', 'IBR_', 'APC_')) else 'generator'
        dyd.append(f'  <dyn:connect id1="{eid}" var1="event_state1" id2="{gen}" var2="{pre}_switchOffSignal2"/>')
    ev_line('TRIP500_1', 'L500_1', T0)
    ev_line('TRIP500_2', 'L500_2', T0)
    t_split = T0 + (T_SPLIT_PDCE if case == 'pdce' else T_SPLIT_ACTUAL)
    ev_line('SPLIT_1', 'L220_1', t_split)
    ev_line('SPLIT_2', 'L220_2', t_split)
    if case == 'actual':
        for b, _, _, t in S_BLOCKS:
            ev_gen('TRIP_SS_' + b, 'SS_' + b, T0 + t)
        for dname, _, t in S_DER_TRIPS:
            ev_gen('TRIP_DER_' + dname, 'DER_' + dname, T0 + t)
    # AGS in the north: over-frequency protection on the assigned units (works in every scenario)
    for (hz, _, _), gid in zip(AGS, ['IBR_NA1', 'SN_A2', 'SN_A3']):
        par.append(f'  <set id="AGS_{gid}"><par type="DOUBLE" name="speedProtection_OmegaMinPu" value="0.5"/>'
                   f'<par type="DOUBLE" name="speedProtection_OmegaMaxPu" value="{hz/F:.5f}"/>'
                   f'<par type="DOUBLE" name="speedProtection_tLagAction" value="0.05"/></set>\n')
        dyd.append(f'  <dyn:blackBoxModel id="AGS_{gid}" lib="SpeedProtection" parFile="chile2a.par" parId="AGS_{gid}"/>')
        dyd.append(f'  <dyn:connect id1="AGS_{gid}" var1="speedProtection_omegaMonitoredPu" id2="SN_R" var2="generator_omegaPu_value"/>')
        pre = 'load' if gid.startswith('IBR_') else 'generator'
        dyd.append(f'  <dyn:connect id1="AGS_{gid}" var1="speedProtection_switchOffSignal" id2="{gid}" var2="{pre}_switchOffSignal2"/>')
    # UFLS in the south, on the frequency of the main south machine
    col = 1 if case == 'actual' else 2
    steps = [(hz, mw[col] if False else (s[col])) for s in UFLS for hz, mw in [(s[0], s)]]
    upar = [f'<par type="INT" name="ufls_NbSteps" value="10"/>' if False else '',
            f'<par type="DOUBLE" name="ufls_tLagAction" value="{0.15}"/>', f'<par type="DOUBLE" name="ufls_tFilter" value="0.01"/>']
    for i in range(10):
        if i < len(steps):
            hz, mw = steps[i]
            upar.append(f'<par type="DOUBLE" name="ufls_omegaThresholdPu_{i}_" value="{hz/F:.5f}"/><par type="DOUBLE" name="ufls_UFLSStep_{i}_" value="{mw/LOAD_S:.6f}"/>')
        else:
            upar.append(f'<par type="DOUBLE" name="ufls_omegaThresholdPu_{i}_" value="0.5"/><par type="DOUBLE" name="ufls_UFLSStep_{i}_" value="0"/>')
    par.append('  <set id="UFLS_S">' + ''.join(upar) + '</set>\n')
    dyd.append('  <dyn:blackBoxModel id="UFLS_S" lib="UFLS10Steps" parFile="chile2a.par" parId="UFLS_S"/>')
    dyd.append('  <dyn:connect id1="UFLS_S" var1="ufls_omegaMonitoredPu" id2="SS_R" var2="generator_omegaPu_value"/>')
    dyd.append('  <dyn:connect id1="UFLS_S" var1="ufls_deltaPQfiltered" id2="LOAD_S" var2="load_deltaP"/>')
    dyd.append('  <dyn:connect id1="UFLS_S" var1="ufls_deltaPQfiltered" id2="LOAD_S" var2="load_deltaQ"/>')

    with open(os.path.join(d, 'chile2a.par'), 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<parametersSet xmlns="http://www.rte-france.com/dynawo">\n')
        ALGPAR = ''.join(f'    <par type="{t}" name="{k}" value="{v}"/>\n' for t, k, v in [('DOUBLE','fnormtolAlg','1e-4'),('DOUBLE','fnormtolAlgJ','1e-4'),('DOUBLE','initialaddtolAlg','0.1'),('DOUBLE','initialaddtolAlgJ','0.1'),('INT','msbsetAlg','5'),('INT','msbsetAlgJ','1'),('INT','mxiterAlg','30'),('INT','mxiterAlgJ','500'),('DOUBLE','mxnewtstepAlg','100000'),('DOUBLE','mxnewtstepAlgJ','100000'),('DOUBLE','scsteptolAlg','1e-4'),('DOUBLE','scsteptolAlgJ','1e-4')]) 
        f.write(COMMON_PAR.replace('{ALGPAR}', ALGPAR).replace('{MINSTEP}', '1e-6').replace('{ACC}', '1e-6').replace('{LOAD_ALPHA}', '1').replace('{NG}', str(len(sync))).replace('{WEIGHTS}', '\n'.join(weights)))
        f.write(''.join(par))
        f.write('</parametersSet>\n')
    with open(os.path.join(d, 'chile2a.dyd'), 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<dyn:dynamicModelsArchitecture xmlns:dyn="http://www.rte-france.com/dynawo">\n')
        f.write('\n'.join(dyd) + '\n</dyn:dynamicModelsArchitecture>\n')
    crv = ['SS_R generator_omegaPu', 'SN_R generator_omegaPu', 'SS_R generator_PGen', 'SN_R generator_PGen',
           'UFLS_S ufls_deltaPQ', 'LOAD_S load_PPu', 'NETWORK BS2_Upu_value', 'NETWORK BN2_Upu_value',
           'NETWORK L220_1_P1_value', 'NETWORK L500_1_P1_value', 'SS_R generator_thetaInternal_value', 'SN_R generator_thetaInternal_value']
    with open(os.path.join(d, 'chile2a.crv'), 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<curvesInput xmlns="http://www.rte-france.com/dynawo">\n')
        for c in crv:
            m, v = c.split(' ')
            f.write(f'  <curve model="{m}" variable="{v}"/>\n')
        f.write('</curvesInput>\n')
    with open(os.path.join(d, 'chile2a.jobs'), 'w') as f:
        f.write(f'''<?xml version="1.0" encoding="UTF-8"?>
<dyn:jobs xmlns:dyn="http://www.rte-france.com/dynawo">
  <dyn:job name="chile2a {case}">
    <dyn:solver lib="dynawo_SolverIDA" parFile="chile2a.par" parId="IDA"/>
    <dyn:modeler compileDir="outputs/compilation">
      <dyn:network iidmFile="chile2a.iidm" parFile="chile2a.par" parId="Network"/>
      <dyn:dynModels dydFile="chile2a.dyd"/>
      <dyn:precompiledModels useStandardModels="true"/>
      <dyn:modelicaModels useStandardModels="true"/>
    </dyn:modeler>
    <dyn:simulation startTime="0" stopTime="12"/>
    <dyn:outputs directory="outputs">
      <dyn:timeline exportMode="TXT"/>
      <dyn:curves inputFile="chile2a.crv" exportMode="CSV"/>
      <dyn:logs><dyn:appender tag="" file="dynawo.log" lvlFilter="INFO"/></dyn:logs>
    </dyn:outputs>
  </dyn:job>
</dyn:jobs>
''')
    return d




# ---------------- helpers used by the notebook ----------------
INPUTS = [
    ('Demand, north', LOAD_N, 'MW', 'R3 Table 4-1'),
    ('Demand, centre and south', LOAD_S, 'MW', 'R3 Table 4-1'),
    ('Conventional generation, north', GEN_N_CONV, 'MW', 'R3 Table 4-1'),
    ('Conventional generation, centre and south', GEN_S_CONV, 'MW', 'R3 Table 4-1'),
    ('Wind and solar, centre and south', GEN_S_IBR, 'MW', 'R3 Table 4-1'),
    ('Distributed solar (PMGD), centre and south', GEN_S_PMGD, 'MW', 'R3 Table 4-1'),
    ('Inertia, north', INERTIA_N, 'GVAs', 'R3 Table 4-1'),
    ('Inertia, centre and south', INERTIA_S, 'GVAs', 'R3 Table 4-1'),
    ('Flow on 2x500 kV + 220 kV before the event', TRANSFER, 'MW', 'R3 section 4.1'),
    ('Generation trips, centre and south (7 blocks)', sum(b[1] for b in S_BLOCKS), 'MW', 'R2 Table 4'),
    ('Unidentified trips (3 blocks)', sum(d[1] for d in S_DER_TRIPS), 'MW', 'R2 Table 4'),
    ('Generation shedding, north (3 steps)', sum(a[1] for a in AGS), 'MW', 'R2 Table 5'),
    ('Load shedding as it operated', sum(u[1] for u in UFLS), 'MW', 'R2 Tables 5 and 6'),
    ('Load shedding as designed', sum(u[2] for u in UFLS), 'MW', 'R2 Tables 5 and 6'),
    ('220 kV path opens after the first trip', T_SPLIT_ACTUAL, 's', 'R2, R3, R4'),
]


def run_case(case):
    d = write_case(case, NETWORK[0], NETWORK[1])
    out = subprocess.run([DYN, 'jobs', 'chile2a.jobs'], cwd=d, capture_output=True, text=True)
    return d


def south_frequency(case):
    d = pd.read_csv(os.path.join(HERE, 'runs', case, 'outputs', 'curves', 'curves.csv'), sep=';')
    t = d['time'] - T0
    return t, 50 * d['SS_R_generator_omegaPu'], d['time'].iloc[-1] >= 11.99


NETWORK = [None, None]
