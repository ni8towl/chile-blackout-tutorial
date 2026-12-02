# Rebuild the Chilean Blackout with Free Tools (Command Reference)

A follow along companion to the Ni8towl video. Every command is here, in order, with a short note on why it is there. Copy each block, paste it, press Enter.

<div class="stagemap">
<span>Windows</span><i>›</i><span>Ubuntu (WSL)</span><i>›</i><span>Two tools</span><i>›</i><span>Folder and venv</span><i>›</i><span>PowSyBl</span><i>›</i><span>Dynawo</span><i>›</i><span>Notebook</span><i>›</i><span class="end">Result</span>
</div>

> **Two videos.** The **main video** tells the story of 25 February 2025: what happened, why each defence failed, and what every grid can learn. This **follow along video** rebuilds it with you, step by step, using the commands and values on this page. Watch the main video first if you want the full story. (Video links are added on release day.)

> **The model is ours, not the grid operator's.** It is a simplified two area model built from published numbers. It shows the mechanism of 25 February 2025. It is not the system operator's model.

> **Where you type.** Two places, and each block says which:
>
> - **PowerShell** on Windows, only once, to install WSL.
> - **The Ubuntu window** (or a terminal on a Linux PC) for everything else. The prompt looks like `ni8towl@chile:~$`, with your own user name.
>
> The `$` at the start of a prompt is the computer talking. You type only what comes after it.
>
> **To paste in the Ubuntu window**, press **Ctrl+Shift+V** or right click. Ctrl+V does not paste in every terminal.

---

## What you need

| Part | What you need |
|---|---|
| Part 1 | RelaySimTest 5.20 or newer (Windows). Free download after a short registration. |
| Part 2 | A Windows 10 (version 2004 or later) or Windows 11 PC with WSL, or a Linux PC with Python 3.12 or 3.13. |

---

# PART 1: RelaySimTest

### P1.1 Download

Go to **omicronenergy.com** and open the **RelaySimTest** page. Fill in the short form under **Download Software Demo** to register. The download is free. You need **version 5.20 or newer**, for the inverter model.

RelaySimTest simulates the power system and shows the currents and voltages a relay would see, with no test set connected. In this tutorial there is no fault: only breaker and source events. You need a CMC test set and a licence only to inject these signals into a real relay, and a separate licence to inject with the inverter model.

### P1.2 The diagram we build

[The single line diagram we build in the video (PNG).](relaysimtest_single_line_diagram.png)

[![The single line diagram we build in RelaySimTest](relaysimtest_single_line_diagram.png)](relaysimtest_single_line_diagram.png)

### P1.3 Settings to enter

Every value we type in the video, in the order we build. Pause the video and copy them from here. They are typical 220 kV values for a model similar to Chile, not the real lines.

| Element | What to enter |
|---|---|
| System under Test | Default voltage 220 kV, 50 Hz. Tip: set this first and you type less. In the video we set it at the end. |
| South system (source) | 220 kV, SIR 0.33, phase angle 0°, fed line Circuit 1. |
| North system (source) | 220 kV, SIR 0.33, phase angle 20° (a heavier flow before the event), fed line Circuit 1. |
| Circuit 1 and Circuit 2 | 220 kV, 90 km. R1 0.06, X1 0.40, R0 0.30, X0 1.20 Ω/km. RelaySimTest shows small values in mΩ/km: 0.06 Ω/km appears as 60.000 mΩ/km. Circuit 2 is a copy of Circuit 1: select the line with its breakers and its current and voltage transformers, then Home, Duplicate elements. The copies keep their names. That is fine for this tutorial. |
| Relay A (circuit 1, Nueva Pan de Azúcar end) | CT A 800/1 A. VT A 220 kV/100 V (the 220 kV follows the bus). No injection in this tutorial. |
| CT B and VT B (circuit 1, Punta Colorada end) | CT B 800/1 A. VT B already reads 220 kV/100 V. |
| Autotransformers (2) | Names AT South and AT North. Autotransformer element, YNa0. Primary 500 kV, secondary 220 kV, 750 MVA, vsc 12 %, real part 0.3 %. Delta compensation winding on, neutral solidly earthed. The 220 kV side faces its bus. |
| 500 kV line | Name 500kV corridor. 200 km. R1 0.02, X1 0.32, R0 0.25, X0 1.00 Ω/km. |
| Corridor breakers (4) | Circuit breaker, initial state closed. They trip in the test case at 0.5 s. |
| North solar (inverter) | Home, Source, Inverter, at Punta Colorada. It arrives as "Grid-following inverter 1": name it North solar. Rated voltage 220 kV, rated power 500 MVA, active power 80 %, reactive power 0 %, current limit 1.2 p.u., negative sequence off, fault ride through k1 2.0 (the default). |

> **Check:** after you propagate the voltage, both buses read 220 kV.

### P1.4 Test case 1: the 25 February sequence

Leave the power system: in the **Test cases** list on the left, right-click and choose **Add test case**. Pick **Simulation test** and click **Add test case**. Rename it **25 Feb Sequence**. To open it, click the small arrow at the left of the test case in the Test Manager. End time: **6000 ms**. Add the events in this order. Click the element in the diagram first, then use the Scenario Tools tab. For a breaker: Add breaker event, then Trip. For a source: Add infeed event, then pick the event type (for example Add phase slip event). For a phase slip, choose **Phase slip enabled** or **Phase slip disabled** under Event Settings. Type the time in **Absolute time**.

| Time | Element | Event | Settings |
|---|---|---|---|
| 500 ms | Switch 2, Switch 3, Switch 4, Switch 5 (the four corridor breakers) | Breaker event | Trip |
| 500 ms | North system | Phase slip enabled | Slip angle 180°, slip time period 500 ms |
| 2070 ms | North system | Phase slip disabled | |
| 2070 ms | CB A and CB B on circuit 1, both breakers on circuit 2 | Breaker event | Trip (both ends) |
| 2070 ms | South system | Frequency ramp event | 50 to 47.5 Hz over 3000 ms |
| 2070 ms | North system | Frequency ramp event | 50 to 51 Hz over 3000 ms (illustrative) |
| 5100 ms | Infeed A (the South system breaker) | Breaker event | Trip |

The copies on circuit 2 keep the names CB A and CB B. Trip all four.

RelaySimTest calculates the signals as you add each event, with no test set connected. Do not press Execute: that button injects through a CMC. Relay A's voltage collapses three times, then goes to zero at 2.07 s. Put cursor A at 2.07 s and cursor B at 5.1 s: three seconds from the split to darkness.

Why these times: 2070 ms is the first trip at 500 ms plus the published 1.566 s to the split; 5100 ms is 500 ms plus the measured 4.6 s for the south to reach 47.5 Hz. The main video explains each moment.

### P1.5 Test case 2: the stable swing

Add another test case the same way, and name it **Stable swing**.

| Time | Element | Event | Settings |
|---|---|---|---|
| 500 ms | Switch 2 to Switch 5 | Breaker event | Trip |
| 500 ms | North system | Phase slip enabled | Slip angle 30°, slip time period 500 ms |
| 2070 ms | North system | Phase slip disabled | |

RelaySimTest updates the signals as you add the events. Relay A's current still rises and falls with each swing, but its voltage barely moves.

---

# PART 2: PowSyBl and Dynawo

We run part 2 on Linux. On Windows, Linux is built in: it is called WSL. On a Linux PC, skip Stage 1 and open a terminal.

## Stage 1: Get Ubuntu (Windows only)

### 1.1 Switch on virtualization

WSL needs hardware virtualization. Save your work, then:

1. Open **Start › Power**, hold **Shift** and click **Restart**.
2. Choose **Troubleshoot › Advanced options › UEFI Firmware Settings › Restart**.
3. Find **Intel Virtualization Technology** (also called Intel VT-x or Virtualization Technology) and set it to **Enabled**. On a ThinkPad it is under **Security › Virtualization**. Other makers put it elsewhere: check your model's instructions.
4. **Save changes and exit** (F10 on many PCs) and let Windows start.

Check it: press **Ctrl + Shift + Esc** to open **Task Manager**, then **Performance › CPU**. It should show **Virtualization: Enabled**.

### 1.2 Install WSL and Ubuntu

Open **PowerShell as administrator** (search for PowerShell, right click, Run as administrator), then type:

```powershell
wsl --install -d Ubuntu
```

Two ordinary hyphens before `install`. When it says the changes need a restart, restart the PC (or type `Restart-Computer`).

### 1.3 First start

After the restart, Ubuntu finishes setting up (open **Ubuntu** from the Start menu if no window appears). It asks for:

1. A **Linux user name** (it can differ from your Windows name).
2. A **password**, twice. Nothing shows while you type, not even dots. That is normal. Remember it: the next stage needs it.

Check it works: type `uname -s`. It answers `Linux`.

From here on, every command goes in the Ubuntu window. Next time, open **Ubuntu** from the Start menu (or type `wsl ~` in PowerShell).

## Stage 2: Two tools a fresh Ubuntu does not have yet

```bash
sudo apt update && sudo apt install -y python3-venv unzip
```

`sudo` asks for the password you chose. `apt update` refreshes the list of packages first; without it, the install can fail on a fresh Ubuntu. `python3-venv` makes Python environments, and `unzip` unpacks Dynawo.

> **You should see** lines ending with `Setting up python3-venv` and `Setting up unzip`, then the prompt again.

## Stage 3: A folder and a Python environment

```bash
mkdir ~/chile_blackout && cd ~/chile_blackout
```

The folder lives in Ubuntu's home folder. Keep it there, not under `/mnt/c`: Windows folders are slow from WSL and can stop Dynawo from running.

```bash
python3 -m venv venv && source venv/bin/activate
```

A Python environment keeps this tutorial's packages apart from everything else.

> **You should see** your prompt start with `(venv)`.

## Stage 4: PowSyBl

```bash
pip install pypowsybl==1.17.0 matplotlib
```

PowSyBl builds the grid and runs the load flow. matplotlib draws the plots. The PowSyBl version is pinned to the one we tested.

> **You should see** a last line that starts with `Successfully installed` and includes `pypowsybl-1.17.0`.

## Stage 5: Dynawo 1.7.0

```bash
curl -LO https://github.com/dynawo/dynawo/releases/download/v1.7.0/Dynawo_Linux_v1.7.0.zip
```

```bash
unzip -q Dynawo_Linux_v1.7.0.zip
```

Dynawo runs the dynamic simulation: the seconds after the trip.

> **You should see**, when you type `ls`: the zip file and a folder called `dynawo`.

## Stage 6: The notebook and the helper

```bash
curl -LO https://ni8towl.github.io/chile-blackout-tutorial/chile2a_tutorial.ipynb
```

```bash
curl -LO https://ni8towl.github.io/chile-blackout-tutorial/chile2a_dynawo.py
```

The notebook is the tutorial. The helper holds the published numbers and writes the long Dynawo input files for us. Both must be in the same folder as the `dynawo` folder.

> **You should see**, when you type `ls`: `chile2a_dynawo.py`, `chile2a_tutorial.ipynb`, `dynawo`, the zip file and `venv`.

If you unzip Dynawo somewhere else, change this line in the helper:

```python
DYN = os.path.join(HERE, 'dynawo', 'dynawo.sh')   # where you unpacked Dynawo
```

## Stage 7: JupyterLab

```bash
pip install jupyterlab
```

```bash
jupyter lab
```

> **You should see** a link that starts with `http://localhost:8888/lab?token=`.

In the Ubuntu window, hold **Ctrl** and click the link that `jupyter lab` prints. It opens in your browser (on Windows, your Windows browser). Open `chile2a_tutorial.ipynb` and run the cells from top to bottom.

---

## Check your result

The last cell prints the south island's frequency in two runs. You should see:

| Run | Result |
|---|---|
| actual (as it happened) | reaches 47.5 Hz at 4.81 s |
| compliant (grid code compliant) | survives, lowest 48.67 Hz |

The load flow cell shows about **1,854 MW** on the 500 kV double circuit (the notebook prints it as "500 kV line") and **322 MW** on the 220 kV path.

The plot cell draws this. The red line is the run as it happened; the teal line is the run with grid code compliant settings. The black diamond is the real measurement: 47.5 Hz at 4.6 s.

![The notebook's plot of the south island's frequency](result_plot.png)

---

## If something goes wrong

| What you see | What to do |
|---|---|
| `wsl --install -d Ubuntu` reports a virtualization error | Switch on virtualization (Stage 1.1), then run it again. |
| No Ubuntu window after the restart | Open **Ubuntu** from the Start menu. |
| Nothing appears while you type the password | That is normal. Type it and press Enter. |
| Ctrl+V does nothing | Paste with **Ctrl+Shift+V** or right click. |
| `jupyter: command not found`, or the notebook cannot find `pypowsybl` | The Python environment is off. Run `cd ~/chile_blackout`, then `source venv/bin/activate`. |
| The notebook cannot find `dynawo.sh` | The notebook, the helper and the `dynawo` folder must be in the same folder. If Dynawo is somewhere else, change line 45 of the helper (Stage 6). |

## Next time

The Python environment is off in every new Ubuntu window. To come back:

```bash
cd ~/chile_blackout
```

```bash
source venv/bin/activate
```

```bash
jupyter lab
```

---

## Tested on

- Linux (Python 3.13) and WSL2 with Ubuntu 24.04 (Python 3.12.3), with pypowsybl 1.17.0 and Dynawo 1.7.0 (Linux release). Both gave the results above.
- The Windows steps (virtualization, `wsl --install -d Ubuntu`, first start) were tested on a Windows laptop with an Intel processor.
- Dynawo also has a Windows release. Our helper uses the Linux one.

## Licence

The notebook and the helper are MIT licensed (see LICENSE). PowSyBl and Dynawo are open source under the Mozilla Public License 2.0. RelaySimTest is OMICRON software under OMICRON's licence terms.
