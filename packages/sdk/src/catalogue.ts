import {catalogue} from "./catalogue.generated.js";

export interface Starter {
  readonly key: string;
  readonly title: string;
  readonly purpose: string;
  readonly clause: string;
  readonly source: string;
  readonly roles: Readonly<Record<string, string>>;
  readonly decisions: readonly string[];
}

export interface ToolkitLibrary {
  readonly key: string;
  readonly modulePath: string;
}

const starters = Object.freeze(catalogue.starters.map(starter =>
  Object.freeze({...starter, roles: Object.freeze(starter.roles), decisions: Object.freeze(starter.decisions)}),
));
const libraries = Object.freeze(catalogue.libraries.map(library => Object.freeze(library)));

export function listStarters(): readonly Starter[] {
  return starters;
}

export function getStarter(key: string): Starter | undefined {
  return starters.find(starter => starter.key === key);
}

export function listLibraries(): readonly ToolkitLibrary[] {
  return libraries;
}
