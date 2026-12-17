package main

import (
	"encoding/json"
	"fmt"
	gateway "github.com/mickael-kerjean/filestash/server/plugin/plg_gateway_seafile_s3"
	"os"
)

func main() {
	var input []gateway.Profile
	if json.NewDecoder(os.Stdin).Decode(&input) != nil || len(input) == 0 {
		os.Exit(2)
	}
	failed := false
	for _, c := range input {
		if err := c.Verify(); err != nil {
			fmt.Printf("%s metadata check failed (%T)\n", c.Bucket, err)
			failed = true
			continue
		}
		fmt.Printf("%s native %s root verified\n", c.Bucket, c.Backend)
	}
	if failed {
		os.Exit(1)
	}
}
