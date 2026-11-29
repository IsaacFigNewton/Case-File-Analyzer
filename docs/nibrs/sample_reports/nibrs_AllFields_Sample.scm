(nibrs-report
  (person
    (victim
      (person-victim1
        (id "PersonVictim1")
        (age 32)
        (ethnicity "N")
        (race "B")
        (resident-status "R")
        (sex "M")
        (sequence-number "1")
        (victim-type "L")
        (injury-type "N")
        (assault-circumstances "01")
        (homicide-circumstances "C")
        (activity-code "10")
        (assignment-type "G")
        (other-jurisdiction-ori "WVNDX01"))
      (person-victim2
        (id "PersonVictim2")
        (age "BABY")
        (ethnicity "U")
        (race "W")
        (resident-status "R")
        (sex "M")
        (sequence-number "2")
        (victim-type "I")
        (injury-type "N")
        (assault-circumstances "10")
        (homicide-circumstances "G")))
    (subject
      (person-subject1
        (id "PersonSubject1")
        (age-min 25)
        (age-max 30)
        (ethnicity "N")
        (race "W")
        (sex "F")
        (sequence-number "1")))
    (arrestee
      (person-arrestee1
        (id "PersonArrestee1")
        (age 25)
        (ethnicity "N")
        (race "W")
        (resident-status "R")
        (sex "F")
        (sequence-number "1")
        (armed-with "12")
        (juvenile-disposition "H")
        (multiple-arrestee-indicator "N"))))
  (incident
    (incident-54236732
      (id "54236732")
      (date "2016-02-19T10:00:00")
      (report-date "2016-02")
      (cargo-theft-indicator true)
      (exceptional-clearance-code "A")
      (exceptional-clearance-date "2016-02-25")
      (report-date-indicator false)))
  (agency
    (agency-wvndx0100
      (ori "WVNDX0100")
      (type "reporting")))
  (organization
    (submitting-org-fbi111111
      (ori "FBI111111")
      (type "submitting")))
  (offense
    (offense-offense1
      (id "Offense1")
      (ucr-code "64A")
      (criminal-activity-code "N")
      (bias-motivation "NONE")
      (premises-entered 1)
      (suspected-of-using "N")
      (entry-method "F")
      (weapon-force "11A")
      (attempted false)))
  (location
    (location-location1
      (id "Location1")
      (category-code "58")))
  (property
    (item-property1
      (status "NONE")
      (value 12000)
      (recovery-date "2016-02-24")
      (description "01")
      (quantity 1)))
  (substance
    (substance-substance1
      (drug-type "X")
      (quantity 1.5)
      (unit "XX")))
  (arrest
    (arrest-arrest1
      (id "Arrest1")
      (transaction-number "12345")
      (date "2016-02-28")
      (charge-code "64A")
      (type "O")))
  (message-metadata
    (message-metadata-123456
      (id "123456")
      (timestamp "2017-03-23T03:00:00")
      (version "4.1")))
  (report
    (report-header
      (category "GROUP A INCIDENT REPORT")
      (action "I")))
  (relationships
    (reported
      (source "agency-wvndx0100")
      (target "incident-54236732"))
    (submitted
      (source "submitting-org-fbi111111")
      (target "report-header"))
    (has-offense
      (source "incident-54236732")
      (target "offense-offense1"))
    (occurred-at
      (source "offense-offense1")
      (target "location-location1"))
    (involves-property
      (source "incident-54236732")
      (target "item-property1"))
    (involves-substance
      (source "incident-54236732")
      (target "substance-substance1"))
    (has-victim
      (source "incident-54236732")
      (target "person-victim1"))
    (has-victim
      (source "incident-54236732")
      (target "person-victim2"))
    (has-subject
      (source "incident-54236732")
      (target "person-subject1"))
    (has-arrestee
      (source "incident-54236732")
      (target "person-arrestee1"))
    (victimized
      (source "offense-offense1")
      (target "person-victim1"))
    (victimized
      (source "offense-offense1")
      (target "person-victim2"))
    (relationship
      (source "person-subject1")
      (target "person-victim1")
      (properties (type "Acquaintance")))
    (relationship
      (source "person-subject1")
      (target "person-victim2")
      (properties (type "Stranger")))
    (arrested
      (source "arrest-arrest1")
      (target "person-arrestee1"))
    (resulted-in-arrest
      (source "incident-54236732")
      (target "arrest-arrest1"))
    (contains
      (source "message-metadata-123456")
      (target "report-header"))
    (documents
      (source "report-header")
      (target "incident-54236732"))))