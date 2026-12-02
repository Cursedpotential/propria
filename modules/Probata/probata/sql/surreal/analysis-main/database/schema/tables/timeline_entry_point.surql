DEFINE TABLE OVERWRITE timeline_entry_point TYPE NORMAL SCHEMAFULL COMMENT 'id = [timeline_entry]; exists only when the entry has a point' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE entry ON timeline_entry_point TYPE record<timeline_entry> REFERENCE ON DELETE CASCADE PERMISSIONS FULL;
DEFINE FIELD OVERWRITE point ON timeline_entry_point TYPE geometry<point> PERMISSIONS FULL;
DEFINE INDEX OVERWRITE timeline_entry_point_spatial ON timeline_entry_point FIELDS point SPATIAL;
