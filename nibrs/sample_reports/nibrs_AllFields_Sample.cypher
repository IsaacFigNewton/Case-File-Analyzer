// NIBRS XML to OpenCypher Knowledge Graph Transformation
// This represents a crime incident report with all associated entities and relationships

// 1. Create the main Incident node
CREATE (incident:Incident {
  id: "54236732",
  date: datetime("2016-02-19T10:00:00"),
  reportDate: date("2016-02"),
  cargoTheftIndicator: true,
  exceptionalClearanceCode: "A",
  exceptionalClearanceDate: date("2016-02-25"),
  reportDateIndicator: false
});

// 2. Create the Reporting Agency
CREATE (agency:Agency {
  ori: "WVNDX0100",
  type: "reporting"
});

// 3. Create the Submitting Organization
CREATE (submittingOrg:Organization {
  ori: "FBI111111",
  type: "submitting"
});

// 4. Create the Offense
CREATE (offense:Offense {
  id: "Offense1",
  ucrCode: "64A",
  criminalActivityCode: "N",
  biasMotivation: "NONE",
  premisesEntered: 1,
  suspectedOfUsing: "N",
  entryMethod: "F",
  weaponForce: "11A",
  attempted: false
});

// 5. Create the Location
CREATE (location:Location {
  id: "Location1",
  categoryCode: "58"
});

// 6. Create Property/Item
CREATE (item:Property {
  status: "NONE",
  value: 12000,
  recoveryDate: date("2016-02-24"),
  description: "01",
  quantity: 1
});

// 7. Create Substance (Drug)
CREATE (substance:Substance {
  drugType: "X",
  quantity: 1.5,
  unit: "XX"
});

// 8. Create Person entities
// Victim 1 (Officer)
CREATE (person1:Person:Victim:Officer {
  id: "PersonVictim1",
  age: 32,
  ethnicity: "N",
  race: "B",
  residentStatus: "R",
  sex: "M",
  sequenceNumber: "1",
  victimType: "L",
  injuryType: "N",
  assaultCircumstances: "01",
  homicideCircumstances: "C",
  activityCode: "10",
  assignmentType: "G",
  otherJurisdictionORI: "WVNDX01"
});

// Victim 2 (Individual)
CREATE (person2:Person:Victim {
  id: "PersonVictim2",
  age: "BABY",
  ethnicity: "U",
  race: "W",
  residentStatus: "R",
  sex: "M",
  sequenceNumber: "2",
  victimType: "I",
  injuryType: "N",
  assaultCircumstances: "10",
  homicideCircumstances: "G"
});

// Subject/Offender
CREATE (person3:Person:Subject {
  id: "PersonSubject1",
  ageMin: 25,
  ageMax: 30,
  ethnicity: "N",
  race: "W",
  sex: "F",
  sequenceNumber: "1"
});

// Arrestee
CREATE (person4:Person:Arrestee {
  id: "PersonArrestee1",
  age: 25,
  ethnicity: "N",
  race: "W",
  residentStatus: "R",
  sex: "F",
  sequenceNumber: "1",
  armedWith: "12",
  juvenileDisposition: "H",
  multipleArresteeIndicator: "N"
});

// 9. Create Arrest record
CREATE (arrest:Arrest {
  id: "Arrest1",
  transactionNumber: "12345",
  date: date("2016-02-28"),
  chargeCode: "64A",
  type: "O"
});

// 10. Create Message Metadata
CREATE (message:MessageMetadata {
  id: "123456",
  timestamp: datetime("2017-03-23T03:00:00"),
  version: "4.1"
});

// 11. Create Report Header
CREATE (report:Report {
  category: "GROUP A INCIDENT REPORT",
  action: "I"
});

// 12. Establish Relationships

// Agency relationships
MATCH (incident:Incident {id: "54236732"}), (agency:Agency {ori: "WVNDX0100"})
CREATE (agency)-[:REPORTED]->(incident);

MATCH (submittingOrg:Organization {ori: "FBI111111"}), (report:Report)
CREATE (submittingOrg)-[:SUBMITTED]->(report);

// Incident relationships
MATCH (incident:Incident {id: "54236732"}), (offense:Offense {id: "Offense1"})
CREATE (incident)-[:HAS_OFFENSE]->(offense);

MATCH (offense:Offense {id: "Offense1"}), (location:Location {id: "Location1"})
CREATE (offense)-[:OCCURRED_AT]->(location);

// Property relationships
MATCH (incident:Incident {id: "54236732"}), (item:Property)
CREATE (incident)-[:INVOLVES_PROPERTY]->(item);

MATCH (incident:Incident {id: "54236732"}), (substance:Substance)
CREATE (incident)-[:INVOLVES_SUBSTANCE]->(substance);

// Person relationships to incident
MATCH (incident:Incident {id: "54236732"}), (person1:Person {id: "PersonVictim1"})
CREATE (incident)-[:HAS_VICTIM]->(person1);

MATCH (incident:Incident {id: "54236732"}), (person2:Person {id: "PersonVictim2"})
CREATE (incident)-[:HAS_VICTIM]->(person2);

MATCH (incident:Incident {id: "54236732"}), (person3:Person {id: "PersonSubject1"})
CREATE (incident)-[:HAS_SUBJECT]->(person3);

MATCH (incident:Incident {id: "54236732"}), (person4:Person {id: "PersonArrestee1"})
CREATE (incident)-[:HAS_ARRESTEE]->(person4);

// Offense-Victim relationships
MATCH (offense:Offense {id: "Offense1"}), (person1:Person {id: "PersonVictim1"})
CREATE (offense)-[:VICTIMIZED]->(person1);

MATCH (offense:Offense {id: "Offense1"}), (person2:Person {id: "PersonVictim2"})
CREATE (offense)-[:VICTIMIZED]->(person2);

// Subject-Victim relationships (with relationship type)
MATCH (person3:Person {id: "PersonSubject1"}), (person1:Person {id: "PersonVictim1"})
CREATE (person3)-[:RELATIONSHIP {type: "Acquaintance"}]->(person1);

MATCH (person3:Person {id: "PersonSubject1"}), (person2:Person {id: "PersonVictim2"})
CREATE (person3)-[:RELATIONSHIP {type: "Stranger"}]->(person2);

// Arrest relationships
MATCH (arrest:Arrest {id: "Arrest1"}), (person4:Person {id: "PersonArrestee1"})
CREATE (arrest)-[:ARRESTED]->(person4);

MATCH (incident:Incident {id: "54236732"}), (arrest:Arrest {id: "Arrest1"})
CREATE (incident)-[:RESULTED_IN_ARREST]->(arrest);

// Message and Report relationships
MATCH (message:MessageMetadata), (report:Report)
CREATE (message)-[:CONTAINS]->(report);

MATCH (report:Report), (incident:Incident {id: "54236732"})
CREATE (report)-[:DOCUMENTS]->(incident);


// Additional query examples for analysis:

// Query 1: Find all victims of a specific incident
// MATCH (i:Incident {id: "54236732"})-[:HAS_VICTIM]->(v:Victim)
// RETURN v.age, v.sex, v.race, v.victimType;

// Query 2: Find relationships between subjects and victims
// MATCH (s:Subject)-[r:RELATIONSHIP]->(v:Victim)
// RETURN s.sex, s.race, r.type, v.age, v.sex, v.race;

// Query 3: Find all offenses with weapons involved
// MATCH (o:Offense)
// WHERE o.weaponForce IS NOT NULL
// RETURN o.ucrCode, o.weaponForce, o.attempted;

// Query 4: Find incidents with cargo theft
// MATCH (i:Incident)
// WHERE i.cargoTheftIndicator = true
// RETURN i.id, i.date, i.exceptionalClearanceCode;