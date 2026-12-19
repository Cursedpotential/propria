# Historical observation quality

Start with sampling cadence and missingness. Document a defensible gap limit from the acquisition process. Sweep several limits and report how much support changes. A position sample establishes neither presence throughout the gap nor a particular person's conduct.

## Spatial and temporal support

Spatial DBSCAN connects density-reachable neighbors in a spherical model. Radius is inclusive and min_samples counts the point itself. Border allocation can depend on input order. Repeated samples affect density. Index arrays refer to input rows, the bounding box is a simple degree envelope and can be wide at the date line. First and last sample give a span. For support, sort globally, split on intervening noise or a different cluster and on gaps greater than gap_s. Sum only adjacent supported differences. This is a gap-limited interpolation assumption. For samples at 0, 60, 120, 86400, 86460 and 86520 seconds, a 60-second gap limit yields six samples, 86,520 seconds of span, two episodes and 240 supported seconds. Continuous duration stays unknown.

Compare [MovingPandas diameter and duration stops](https://movingpandas.readthedocs.io/en/main/api/trajectorystopdetector.html) when a bounded extent is the scientific definition. Split on acquisition gaps first. Unlike density reachability, a diameter bound limits chaining. Compare [DBSCAN behavior](https://scikit-learn.org/stable/modules/clustering.html#dbscan) across sampling rates and reversed order. These checks illustrate method sensitivity. They do not establish population accuracy.

## Motion

An ordinary 600 m outward and 600 m return journey over ten minutes averages 7.2 km/h. A three-point return flag can describe that trip or jitter. There is no validated probability. For a speed bound, supply the sum of timing uncertainties as elapsed_error_s and each endpoint's bounded radial error. A reported statistical accuracy radius may lack a hard-bound interpretation. If unknown pass null. At 400 m in one second with 25 m per endpoint and no time uncertainty, the modeled range is 1,260 to 1,620 km/h. A lower limit above the selected threshold is incompatible under those assumptions. A small displacement cannot override the test. Timestamp ties and reversed time are unassessable. Precision overlapping a tie is ambiguous. No physical-source partition follows.

For calibration research, separate instruments and collection periods between training and validation, measure false positives on ordinary journeys and error bursts, and compare reliability curves on independent labeled truth. No such score is exposed here.

## Time and aggregation

Use clock with explicit offsets. Local display uses IANA zones. A fold may repeat a local hour with different offsets. A naive time or unknown offset needs source clarification. Clock-minute bins are UTC calendar groups. Fractional elapsed time is a separate signed measure. Use coverage only for supplied intervals of a common time basis. It reports row sums and half-open interval unions separately for observed and inferred inputs. A union of overlapping exports measures covered time. It does not prove the rows are duplicate observations.
