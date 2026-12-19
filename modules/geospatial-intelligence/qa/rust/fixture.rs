fn main() {
    let times = [0, 60, 120, 86400, 86460, 86520];
    let points = times.map(|ts_s| TimedPoint { lon: 0.0, lat: 0.0, ts_s }).to_vec();
    let observed_coverage_s = (times[2] - times[0]) + (times[5] - times[3]);
    let clusters = dbscan_stay_points(points.clone(), 75.0, 3, 300);
    assert_eq!(clusters.len(), 1);
    let cluster = &clusters[0];
    assert_eq!(cluster.duration_s, 86520);
    assert_eq!(cluster.point_count, 6);
    assert_eq!(cluster.member_indices, [0, 1, 2, 3, 4, 5]);
    assert_eq!(observed_coverage_s, 240);
    println!("gap fixture: {cluster:?}; summed spans of supplied episodes={observed_coverage_s}s");
    let reversed = dbscan_stay_points(points.into_iter().rev().collect(), 75.0, 3, 300);
    assert_eq!(reversed[0].duration_s, cluster.duration_s);

    let second = [0, 60, 120].map(|ts_s| TimedPoint { lon: 1.0, lat: 0.0, ts_s });
    let first = [0, 0, 120].map(|ts_s| TimedPoint { lon: 0.0, lat: 0.0, ts_s });
    let separated = dbscan_stay_points(first.into_iter().chain(second).collect(), 75.0, 3, 0);
    assert_eq!(separated.len(), 2);
    assert_eq!(separated[0].point_count, 3);
    println!("disconnected and duplicate fixture: {separated:?}");

    let edge = vec![TimedPoint { lon: 0.0, lat: 0.0, ts_s: 0 },
                    TimedPoint { lon: 0.001, lat: 0.0, ts_s: 500 }];
    let eps = dist_m(0.0, 0.0, 0.001, 0.0);
    assert_eq!(dbscan_stay_points(edge.clone(), eps, 2, 300).len(), 1);
    assert!(dbscan_stay_points(edge, eps - 0.000001, 2, 300).is_empty());
    println!("reversal and exact distance boundary assertions passed");
}
