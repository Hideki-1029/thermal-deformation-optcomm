#import "template.typ": project

#show: project.with(
  title-ja: "Hierarchical Prediction and Feedforward Correction of Time-Varying Thermal Line-of-Sight Bias for Coarse Acquisition in Satellite Optical Communications",
  language: "en",
  caption-separator: [ ],
  authors: ((name-ja: "Hideki Takamoto, M2, Funase-Ikari Laboratory (2026/12/9)"),),
  abstract: [
    Thermoelastic deformation shifts the line of sight (LOS) of a laser communication terminal relative to its star tracker, increasing the search required during coarse acquisition. This study tests whether that shift can be predicted before optical feedback is available and whether the prediction improves acquisition with other pointing errors present. A simplified box bus serves as a numerical test case. Its geometry and equipment mounts are held fixed as illumination, dissipation, coating, and orbital conditions vary across 21 Thermal Desktop and Femap/Nastran cases. A 16-coefficient model uses the temperature difference between opposing panels for orbital variation and the sun face and equipment states for case-dependent offsets. Leave-one-case-out validation gave a median dominant-axis prediction RMSE of 4.9 µrad, compared with a median raw LOS RMS of 615 µrad. In rectangular scan simulations for 14 baseline cases, feedforward correction reduced mean acquisition time from 14.6 to 0.10 s with thermal error alone and from 19.2 to 5.45 s with synthesized nonthermal errors. Success in the combined-error trials increased from 98% to 100%. The results establish feasibility across the tested operating conditions of this bus and show how the remaining nonthermal errors limit the acquisition benefit.
  ],
)

#show figure.caption: set text(size: 9pt)
#show table: set text(size: 8.5pt)
#show table: set par(justify: false, leading: 0.75em, first-line-indent: 0pt)

#let workflow-step(body) = align(center + horizon, rect(
  width: 100%, height: 31pt, inset: 2pt,
  fill: rgb("#eff6fa"), stroke: 0.5pt + rgb("#6d9bb4"), radius: 2pt,
  align(center + horizon)[
    #set par(justify: false, leading: 2.8pt)
    #text(size: 8pt, body)
  ],
))
#let workflow-row(first, second, third) = grid(
  columns: (1fr, auto, 1fr, auto, 1fr), gutter: 2pt, align: center + horizon,
  workflow-step(first), [→], workflow-step(second), [→], workflow-step(third),
)

= Introduction

Narrow optical beams make link establishment sensitive to initial pointing error @2017-kaushal-survey. Before receiving optical feedback, a laser communication terminal (LCT) searches around a direction computed from the predicted orbit and the spacecraft attitude. Even with an accurate attitude estimate, the outgoing beam can be displaced if thermoelastic deformation rotates the LCT relative to the star tracker (STT) that supplies the attitude reference. This relative rotation shifts the coarse-acquisition scan center alongside errors from orbit prediction, attitude determination and control, and alignment @2023-riesing-tbird. If the thermal contribution can be estimated at scan start, feedforward correction should move the target closer to the first search points (@fig-concept).

#figure(
  grid(
    columns: (1fr, 1fr), gutter: 5pt,
    align(center)[
      #text(size: 8.5pt, weight: "bold")[Nominal pointing]
      #image("figure/icso_scan_concept_nominal.png", width: 100%)
    ],
    align(center)[
      #text(size: 8.5pt, weight: "bold")[Feedforward correction]
      #image("figure/icso_scan_concept_corrected.png", width: 100%)
    ],
  ),
  caption: [Concept of coarse acquisition before and after scan-center correction. The shaded regions are illustrative. The simulation uses a fixed scan grid for both strategies. Adapted from the ICSO oral presentation @2026-takamoto-icso.],
)<fig-concept>

Structural and thermal design can reduce the underlying misalignment and shorten acquisition @2023-shi-thermal. For Earth observation instruments, LOS correction has used diurnal variation or observation geometry @2022-hu-thermal-motion @2025-li-thermal-los. The JANUS studies showed that a representative temperature difference could predict the LOS variation of an optical head @2019-turella-janus-stop @2021-turella-janus. In the present system, the reference and the outgoing optical axis are on separate bus panels. Applying temperature-based correction to this configuration raises two questions. First, can the orbital variation and the mean shift of the relative LOS be predicted for an operating condition excluded from coefficient fitting? Second, does removing that thermal component improve acquisition when nonthermal errors still contribute to the search?

The test uses a simplified box structure with a fixed STT and LCT layout. Varying the thermal and operating conditions on this common structure allows the case comparisons to isolate the effect of those inputs on prediction. The two stages of the evaluation follow @fig-workflow. First, thermoelastic analysis on the ground supplies reference LOS time series used to identify and test the prediction model. Then the predicted two-axis bias is used to shift the scan center. Paired acquisition simulations with and without correction determine whether this shift changes search time and success. This design tests transfer across operating conditions on one bus. Applying the method to a different spacecraft requires a new assessment of its thermal and structural response.

#figure(
  block[
    #text(size: 8.5pt, weight: "bold")[Ground model development]
    #v(2pt)
    #workflow-row[Orbit and attitude \ Heat and coatings][Thermal Desktop \ Temperature field][Femap/Nastran \ STT–LCT rotations]
    #v(5pt)
    #text(size: 8.5pt, weight: "bold")[Onboard feedforward]
    #v(2pt)
    #workflow-row[Panel temperatures \ Operating state][Reduced-order \ LOS prediction][Corrected \ scan center]
  ],
  caption: [Research workflow adapted from the ICSO oral presentation @2026-takamoto-icso. The simulated STT–LCT rotations supply the reference LOS used to identify the reduced-order model.],
)<fig-workflow>

= Thermoelastic Analysis

== Spacecraft and operating conditions

The spacecraft is a 590 × 600 × 990 mm box with 10 mm A5052 aluminum shell panels. As shown in @fig-bus, the STT is at the center of the positive-$Z$ (PZ) panel and the LCT is at the center of the negative-$Z$ (MZ) panel. The LCT boresight is approximately along $-Z$. The STT and LCT dissipate 1.5 W and 10 W, respectively, in all cases. The propulsion unit (PROP, 25 W nominal) is on PY, and the power conditioning and distribution unit (PCDU, 10 W) is on MY.

#figure(
  image("figure/fig_td_tdall_femap.png", width: 100%),
  caption: [Common numerical test configuration. Equipment layout (left), Thermal Desktop model (center), and Femap structural mesh (right).],
)<fig-bus>

Mounting the STT and LCT on opposing panels gives a defined path through the bus along which deformation can change their relative orientation. The box therefore serves as a numerical verification model for the prediction and correction chain. The 21 cases use the same shell geometry, material, constraints, and mounting locations. The baseline COLD condition uses an eclipsing, 800 km Sun-synchronous orbit with a local time of ascending node (LTAN) of 06:00. Setting the sun-facing panel's absorptivity and emissivity to 0.5 lets the comparisons among MX, MY, PX, and PY change the illuminated face while holding its optical properties fixed. Cases with the same face and different PROP or PCDU states reveal the effect of local heat loads. Black and Alodine finishes, a continuously illuminated HOT orbit, a 693 km LTAN 18:00 orbit, and half-power PROP operation (12.5 W) probe additional departures from the baseline @2026-takamoto-paper.

== Thermal solution and LOS definition

Thermal Desktop computes the periodic temperature field for each case. Approximately three orbits are sampled at roughly 60.5-s intervals after thermal stabilization, so the comparison concerns the established orbital response. Temperatures mapped to the shell model drive the Femap/Nastran thermoelastic solution with a 3–2–1 constraint near the STT mount. Rotations at the mounting-center nodes approximate the equipment attitudes and provide a common reference for comparing predictor errors across cases.

For a far-field link, the pointing error due to translation scales inversely with link range. The error modeled here is the relative rotation of the outgoing LCT optical axis with respect to the thermally rotated STT attitude reference (@fig-los). With both rotations expressed about axes transverse to the nominal boresight, the two-component thermal LOS error is
$ bold(theta)_"th" = bold(theta)_"LCT" - bold(theta)_"STT". $ <eq-los>

#figure(
  grid(
    columns: (0.76fr, 1fr), gutter: 5pt, align: center + horizon,
    image("figure/icso_stt_lct_deformation.png", width: 100%),
    image("figure/fig_los_definition.png", width: 100%),
  ),
  caption: [Representative deformed bus in Femap (left) and far-field thermal LOS definition (right), following the ICSO oral presentation @2026-takamoto-icso.],
)<fig-los>

== Thermal LOS characteristics

The illuminated face organizes the simulated response. The axis with the larger within-orbit LOS variation is $x$ for MX and PX illumination and $y$ for MY and PY illumination. The raw dominant-axis RMS spans roughly 150–1280 µrad, indicating that the expected search burden depends strongly on which face is illuminated. The other axis varies only slightly within an orbit, yet carries a substantial mean offset in some cases: approximately $-600$ µrad for MX/PX and $+20$ µrad for MY/PY before additional dissipation. An estimator used to center a two-dimensional scan therefore needs to account for the offsets on both axes, even if one temperature-driven term captures most of the variation.

Two comparisons determine the form of the estimator. In Case 04, the opposing-panel temperature difference follows the shape of the dominant-axis LOS through the orbital cycles (@fig-delta). In the four MY cases, changing equipment dissipation shifts the LOS level while much of the orbital waveform is retained (@fig-heat). Taken together, these observations support fitting a common temperature sensitivity within a sun face and predicting a separate offset for each operating state. The first term follows the temperature gradient associated with bus-scale bending. The second accounts for the remaining shift of the mean LOS between cases.

#figure(
  image("figure/case04_deltaT_far_field_los_y.png", width: 100%),
  caption: [Case 04 with MY facing the Sun and both additional units ON. The MY–PY center temperature difference (left) follows a similar orbital waveform to the $y$-axis relative LOS angle (right).],
)<fig-delta>

#figure(
  image("figure/my_cases_04_13_14_15_far_field_los_y.png", width: 100%),
  caption: [Dominant-axis LOS for four MY cases under different equipment states. Cases 04 and 13 have PROP ON. Cases 14 and 15 have PROP OFF.],
)<fig-heat>

= Hierarchical Thermal LOS Prediction

== Model and coefficient identification

The first stage describes each training case using a term that varies with temperature and a constant term. From the center temperatures of the sun-facing and opposite panels, define $Delta T(t) = T_"sun"(t) - T_"opp"(t)$. A fit over the first orbit of each training case gives an empirical dominant-axis slope and intercept:
$ theta_"dom"(t) approx b_"case" + a_"case" Delta T(t). $ <eq-level-one>
The mean of the first orbit supplies the empirical offset for the non-dominant axis. Sharing the median fitted slope $a(s)$ among cases with the same sun face $s$ allows a prediction for a new case without fitting its LOS time series.

#block(breakable: false)[
  The second stage estimates the offsets needed to make such a prediction. For each axis role $j in {"dom", "nd"}$, ordinary least squares across training cases relates the empirical offsets to the sun face and operating flags:
  $ b_j = b_(0,j)(s) + g_j(s) (c_(j,P) I_P + c_(j,C) I_C). $ <eq-offset>
]
Here $I_P$ and $I_C$ are one when PROP and PCDU are ON and zero otherwise. The gate $g_j(s)$ is one when axis role $j$ corresponds to the $y$ axis, where these heat loads primarily affect the LOS, and zero otherwise. The prediction is
$ hat(theta)_"dom"(t) = b_"dom" + a(s) Delta T(t), $
$ hat(theta)_"nd"(t) = b_"nd". $ <eq-pred>
The model has four shared slopes, eight sun-face offsets, and four heat-load coefficients, for a total of 16 scalar coefficients. The identified sensitivities for MX, MY, PX, and PY are +30.6, +28.6, −28.1, and −28.7 µrad/K, respectively. The fitted signs follow the sun face and axis convention for this structure.

== Validation on held-out cases

Leave-one-case-out validation tests whether the shared coefficients can be used for an uncalibrated operating case on the same bus. For each fold, the held-out case contributes no LOS data to the slope or either offset fit, including from its first orbit. Its panel temperatures, sun face, and equipment states are then used to predict its LOS over the final two orbits. Across the 21 folds the dominant-axis test RMSE has a median of 4.9 µrad and a mean of 5.5 µrad. For scale, the median raw dominant-axis RMS over the full reference series is 615 µrad (@fig-loo).

#figure(
  image("figure/loo_raw_vs_prediction_rmse.png", width: 100%),
  caption: [Raw dominant-axis LOS RMS over the reference series and held-out prediction RMSE over the final two orbits. The vertical axis is logarithmic.],
)<fig-loo>

Baseline cases generally have a dominant-axis test RMSE of 3–7 µrad. Across held-out cases, the dominant- and non-dominant-axis offset fits give RMSE values of 3.8 and 3.1 µrad, respectively @2026-takamoto-paper. The second value matters because the raw offset on the non-dominant axis in MX/PX exceeds the beacon detection radius by several hundred microradians. The larger dominant-axis errors with the Black coating (13.1 µrad) and half-power PROP (16.4 µrad) identify two conditions where the reduced model loses fidelity. The acquisition evaluation below measures the effect of correction on a subset with common orbit and surface conditions.

= Coarse Acquisition Simulation

== Scan-center correction and error model

Before starting the scan, the predicted two-axis bias is subtracted from the nominal pointing command. With $bold(e)_"nt"$ denoting all nonthermal pointing errors, the scan-center command and the resulting pointing error are
$ bold(theta)_"scan" = bold(theta)_"nom" - hat(bold(theta))_"th", $
$ bold(e) = bold(e)_"nt" + bold(theta)_"th" - hat(bold(theta))_"th". $ <eq-scan>
The simulator starts at the commanded center and searches successive rectangular rings on a 27 × 27 grid (@fig-grid).

#figure(
  image("figure/icso_scan_grid.png", width: 72%),
  caption: [Local scan geometry shown in the ICSO presentation @2026-takamoto-icso. The grid step is 120 µrad and the dashed circle shows the 150 µrad detection radius.],
)<fig-grid>

The configured range is ±1600 µrad, with outermost grid points at ±1560 µrad for a 120 µrad step. Detection occurs when the target falls within 150 µrad of a scan point. The half diagonal of a grid cell is approximately 85 µrad, which gives complete coverage between adjacent points. Each point costs a 0.1 s dwell, and a complete scan takes 72.9 s. The simulated time excludes inter-point slew and settling, and detection is deterministic within the prescribed radius.

The nonthermal error combines orbit prediction error, alignment, attitude error, and low-frequency drift. The orbital component is derived from the difference between a Sentinel-1 two-line element set propagated with SGP4 and a precise ephemeris, projected into the transverse link plane and mapped periodically onto the evaluation interval. Orbit prediction error and thermal LOS can both vary on the approximately 100-min orbital time scale. The feedforward estimator uses temperature and operating state as inputs so that it can predict the thermal component before the initial pointing error is observable. The alignment offset and random attitude error each have a standard deviation of 50 µrad per axis. The drift has an amplitude of 30 µrad and a period of 900 s. Each case uses a fixed nonthermal realization, shared by both strategies for the comparison.

== Acquisition time and success rate

The acquisition test uses 14 COLD baseline-surface cases (04–06, 08–09, and 13–21), with one trial at each of the 301 epochs per case. All feedforward predictions use coefficients fitted with the evaluated case excluded. With thermal error alone, exact thermal correction provides the earliest possible detection against which to compare the reduced model. Adding the same nonthermal error to each member of a pair tests the acquisition benefit under a mixed pointing-error budget. @tab-pat reports arithmetic means of the case-level metrics. Within each case, acquisition times are averaged over successful scans, and the success rate accounts for all trials.

#figure(
  table(
    columns: (1.74fr, 1fr, 0.97fr, 0.89fr),
    inset: (x: 3pt, y: 4pt),
    align: (left, center, center, center),
    table.header([Error and metric], [No correction], [Feedforward], [Exact thermal]),
    [Thermal only, time], [14.6 s], [0.10 s], [0.10 s],
    [Thermal only, success], [100%], [100%], [100%],
    [Combined, time], [19.2 s], [5.45 s], [—],
    [Combined, success], [98%], [100%], [—],
  ),
  caption: [Mean coarse acquisition performance across 14 cases. The exact-thermal column uses the simulated thermal LOS as an ideal correction in the thermal-only test.],
)<tab-pat>

#block(breakable: false)[
  With thermal error alone, feedforward brings the target within the detection radius of the first scan point at every evaluated epoch. The mean residual thermal error magnitude is 9.3 µrad. With nonthermal error present, mean time still falls from 19.2 to 5.45 s. The corrected initial pointing error has a mean magnitude of 448 µrad, leaving a search beyond the first point in many trials.
]

#figure(
  image("figure/pat_nonthermal_case_acquisition_time.png", width: 100%),
  caption: [Per-case mean acquisition time with synthesized nonthermal errors. The asterisks mark cases with failed uncorrected trials.],
)<fig-pat>

The same predictor yields different acquisition outcomes across the cases (@fig-pat). For PY illumination, the combined-error mean times fall from roughly 37–40 s to 1.3–1.8 s, and success rates rise from 88–97% to 100%. The comparably small thermal prediction errors in the PX and MX cases still leave longer searches after correction. The following discussion relates these differences to the error remaining at the scan center.

= Discussion

== What the temperature model captures

The case comparisons support the decomposition into a temperature-driven variation and a state-dependent offset. The independently identified shared slopes have magnitudes between 28 and 31 µrad/K, even though the scale of the raw thermal LOS varies widely with illumination. A common slope within each face captures the shape of the orbital response across several dissipation states. The offset then accounts for condition-dependent shifts that would otherwise displace the corrected scan center over the entire orbit. In particular, roughly 600 µrad on the non-dominant axis of the MX/PX baseline exceeds several grid steps. Predicting the variable axis accurately while leaving that component uncompensated would leave substantially off-center searches.

The departures from the baseline help identify what the model leaves unresolved. With the Black sun-facing coating, the first-orbit fit still gives a slope near 29 µrad/K and the LOS varies more about the fitted curve. This suggests that one panel-center temperature difference captures less of the deformation under that coating. In the half-power case, the PROP flag takes the same value as at full power. The fitted slope is similar, while the held-out prediction of the offset differs from the empirical offset by about 13 µrad, close to the scale of the 16.4 µrad test RMSE. These cases distinguish two ways to improve the model. Additional temperature information could help represent orbital variation under different coatings. A continuous heat-load input could resolve offsets associated with power changes within the same operating state.

== When prediction accuracy improves acquisition

The thermal-only comparison links the prediction error to the detection threshold. At the 150 µrad detection radius, the feedforward residual is small enough for first-point detection at every baseline epoch. Exact thermal correction gives the same 0.10 s mean, because the time metric has a lower limit of one dwell. Under these scan conditions, further reducing thermal RMSE would leave the thermal-only acquisition time at that limit.

With nonthermal error present, the relevant quantity is the two-dimensional vector from the corrected center to the target, as expressed in @eq-scan. In PY Case 08, the mean initial error falls from about 1252 to 292 µrad and the mean acquisition time from 37.5 to 1.31 s. In PX Case 05, the thermal residual also falls well within a detection radius on average (13 µrad), yet the total error remains about 670 µrad and the mean time decreases from 17.4 to 12.1 s. The large correction in Case 08 brings the target within reach of early scan points. In Case 05, a larger nonthermal component keeps the target on later rings. This comparison illustrates why two cases with comparably small thermal residuals can have very different acquisition times. The residual error's magnitude and direction determine when the scan reaches the target.

The reported 72% reduction applies to the evaluated grid, detection rule, and error realizations. The mean times describe successful trials. The separate success rate records the scans that exhausted the search without acquisition, which is especially relevant for the uncorrected PY cases. In flight, changing the orbit error, the beacon detection radius, or the slew and settling times changes how the residual pointing error maps to elapsed time. A flight-specific evaluation would therefore carry the predicted thermal error through that mission's actual pointing budget and acquisition sequence.

== Scope of the numerical verification

Keeping the box geometry fixed makes the held-out results interpretable as transfer across thermal and operating states. It also defines their boundary: the panel temperature proxy and its coefficients reflect how this particular bus and mount layout deform. A different structure can change the temperature gradients that matter, the relative rotations at the mounts, and the adequacy of a single temperature difference. The next validation step is to repeat the same prediction test with a more detailed structural model and different mounting locations, then measure relative rotation under controlled thermal loads to check the thermoelastic reference itself. Sensor placement and measurement error matter at the same scale as the reported accuracy: at roughly 30 µrad/K, a 0.1 K error in the measured temperature difference would contribute about 3 µrad on the dominant axis.

= Conclusions

The two-stage evaluation connects a temperature-based LOS estimate to link acquisition before optical feedback. On the fixed box bus, sharing temperature sensitivities by sun face and predicting offsets from the operating state gave a median held-out dominant-axis RMSE of 4.9 µrad over 21 thermal cases. The box served as a common numerical test case, allowing prediction across operating conditions to be assessed with the same geometry and reference definition.

Across 14 baseline cases, this level of thermal prediction was sufficient for first-point detection in thermal-only trials. With synthesized nonthermal errors, it reduced mean acquisition time from 19.2 to 5.45 s and increased success from 98% to 100%. The acquisition benefit was largest where the thermal bias had driven the target toward the outer scan rings. Once that bias was corrected, the nonthermal pointing error governed the remaining search. The results support using a bus-specific thermal estimate to center the scan, with structural and ground validation needed to establish the estimate for a flight configuration.

#text(size: 9pt)[
  #set par(leading: 4.5pt)
  #bibliography("bibliography.bib", title: [References], style: "bibstyle.csl")
]

