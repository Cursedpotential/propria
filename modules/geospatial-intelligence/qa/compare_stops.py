"""Same positions and times as the six-observation fixture, in a meter CRS."""
import movingpandas as mp,geopandas as gp,pandas as pd
from shapely.geometry import Point
print(mp.__version__,gp.__version__,pd.__version__)
for times in ([0,60,120,86400,86460,86520],[0,60,120],[86400,86460,86520]):
    df=gp.GeoDataFrame(geometry=[Point(0,0) for _ in times],index=pd.to_datetime(times,unit="s"),crs="EPSG:3857")
    tr=mp.Trajectory(df,1)
    stops=mp.TrajectoryStopDetector(tr).get_stop_time_ranges(max_diameter=50,min_duration=pd.Timedelta(seconds=300))
    print(times,'qualifying spans in seconds',[(r.t_n-r.t_0).total_seconds() for r in stops])
