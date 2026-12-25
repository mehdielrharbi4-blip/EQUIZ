import { displayChoices } from "./choice-display"

test("removes complete option prefixes without changing the stored order", () => {
  expect(displayChoices(["D : Quatre", "B : Deux", "A : Un", "C : Trois"])).toEqual(["Quatre", "Deux", "Un", "Trois"])
  expect(displayChoices(["A vector", "B field", "C constant"])).toEqual(["A vector", "B field", "C constant"])
})
