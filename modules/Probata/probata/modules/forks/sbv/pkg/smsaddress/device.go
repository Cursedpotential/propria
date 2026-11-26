package smsaddress

import "strings"

// Address is a native MMS address and its SMS Backup & Restore role.
type Address struct {
	Address string
	Type    string
}

// DeviceLine returns the single number observed on the device side of an MMS.
// A received group record can have several TO addresses, so it cannot establish
// a device line by itself. The original address list stays on the source record.
func DeviceLine(box string, addrs []Address) string {
	var role string
	switch box {
	case "1":
		role = "151" // TO on received MMS
	case "2":
		role = "137" // FROM on sent MMS
	default:
		return ""
	}
	var found string
	for _, addr := range addrs {
		if addr.Type != role || strings.IndexFunc(addr.Address, func(r rune) bool {
			return !strings.ContainsRune("+0123456789 ()-.", r)
		}) >= 0 {
			continue
		}
		line := Party(addr.Address)
		if !strings.HasPrefix(line, "+") || len(line) < 8 || len(line) > 16 {
			continue
		}
		if found != "" && found != line {
			return ""
		}
		found = line
	}
	return found
}
