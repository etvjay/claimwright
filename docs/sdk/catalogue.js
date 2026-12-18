import { catalogue } from "./catalogue.generated.js";
const starters = Object.freeze(catalogue.starters.map(starter => Object.freeze({ ...starter, roles: Object.freeze(starter.roles), decisions: Object.freeze(starter.decisions) })));
const libraries = Object.freeze(catalogue.libraries.map(library => Object.freeze(library)));
export function listStarters() {
    return starters;
}
export function getStarter(key) {
    return starters.find(starter => starter.key === key);
}
export function listLibraries() {
    return libraries;
}
