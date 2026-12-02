DEFINE TABLE OVERWRITE cs_membership_entry TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX OVERWRITE cs_membership_entry_page ON cs_membership_entry FIELDS revision_id, unit_id;
