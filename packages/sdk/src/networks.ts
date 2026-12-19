export interface GnoNetwork {
  readonly chainId: string;
  readonly rpc: string;
}

export const onyxNetwork = Object.freeze({
  chainId: "onyx-1",
  rpc: "https://rpc.onyx.testnets.gno.land",
  web: "https://onyx.testnets.gno.land",
});
