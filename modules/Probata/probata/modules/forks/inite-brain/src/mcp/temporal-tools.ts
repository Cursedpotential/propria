import { NotImplementedException } from '@nestjs/common';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { withTemporalRead } from '../common/temporal-context';
import type { TemporalClocks } from '../common/temporal-store';

/** Bind native read tool callbacks to isolated request clocks while keeping server methods on their original receiver. */
export function temporalReadServer(server: McpServer): McpServer {
  return new Proxy(server, {
    get(target, key) {
      if (key === 'registerTool') return (...registration: unknown[]) => {
        const handler = registration[2] as (input: TemporalClocks, ...rest: unknown[]) => unknown;
        registration[2] = async (input: TemporalClocks, ...rest: unknown[]) => {
          const supported = new Set(['search_knowledge', 'search_multi_hop', 'synthesize', 'graph_retrieve', 'get_entity_profile', 'get_entity_timeline', 'find_related_entities', 'get_fact', 'get_fact_provenance']);
          if ((input.knownAt !== undefined || input.atInstant !== undefined) && !supported.has(String(registration[0]))) {
            throw new NotImplementedException(`Temporal clocks are not supported by ${String(registration[0])}; use native temporal search/entity/graph reads`);
          }
          return withTemporalRead(input, () => handler(input, ...rest));
        };
        return Reflect.apply(target.registerTool, target, registration);
      };
      const value = Reflect.get(target, key, target) as unknown;
      return typeof value === 'function' ? value.bind(target) : value;
    },
  });
}
