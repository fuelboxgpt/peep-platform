-- 0007 — module boundaries for WP3 and WP4A (task S1-R, finding PR-S1-104; owner decision "Fix now in S1", 2026-12-06)
-- Compatibility: CONTRACT (read grants removed); no table or data change. Forward-only (Rev 3.0 M.9).
-- WP3 now reads the structure only through peep.design_model.element_port (called as peep_wp4a), and WP3 and WP4A read
-- the revision state only through peep.revision.state_port (called as peep_wp2). The lockfile tables are written and
-- read only through WP2's functions. Triggers that read wp2.design_revision are SECURITY DEFINER and are not affected.

SET ROLE peep_owner;

REVOKE SELECT ON wp4a.design_object, wp4a.port_instance, wp4a.port_instance_terminal, wp4a.net_instance,
  wp4a.net_membership, wp4a.net_alias, wp4a.port_binding, wp4a.port_binding_endpoint, wp4a.terminal_nc_declaration,
  wp4a.structure_finding FROM peep_wp3;
REVOKE SELECT ON wp2.design_revision FROM peep_wp3, peep_wp4a;
REVOKE SELECT ON wp2.lockfile, wp2.lockfile_package_pin FROM peep_wp3, peep_wp4a, peep_wp5;

RESET ROLE;
