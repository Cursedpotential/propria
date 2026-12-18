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
		if len(os.Args) == 3 {
			if c.Bucket != os.Args[1] {
				continue
			}
			if err := c.VerifySource(os.Args[2]); err != nil {
				fmt.Printf("%s source check failed (%T)\n", c.Bucket, err)
				os.Exit(1)
			}
			fmt.Printf("%s native source revision verified\n", c.Bucket)
			return
		}
		if err := c.Verify(); err != nil {
			fmt.Printf("%s metadata check failed (%T)\n", c.Bucket, err)
			failed = true
			continue
		}
		fmt.Printf("%s native %s root verified\n", c.Bucket, c.Backend)
	}
	if failed || len(os.Args) != 1 {
		os.Exit(1)
	}
}
