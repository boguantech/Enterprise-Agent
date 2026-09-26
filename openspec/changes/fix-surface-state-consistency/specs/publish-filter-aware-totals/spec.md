## ADDED Requirements

### Requirement: Publish job filters are applied before paging and counting
The system MUST accept platform and content-type filters on the publish jobs list and MUST apply each active filter to both the returned rows and the reported total.

#### Scenario: Platform and type filters narrow the total
- **WHEN** a client requests publish jobs with a platform and a content type
- **THEN** the returned rows all match both filters and the reported total counts the same filtered population, not the unfiltered workspace

#### Scenario: No filters are given
- **WHEN** a client requests publish jobs without a platform or content type
- **THEN** the result is unchanged from the unfiltered list

### Requirement: The publish center counts and pager describe one population
The publish center MUST send its platform and content-type filters to the jobs endpoint and MUST present the returned total as the pager total, so the publishable count and the pager describe the same filtered population.

#### Scenario: A filter is applied
- **WHEN** the user selects a platform or a content type
- **THEN** the page refetches with that filter and both the publishable count and the pager total reflect the filtered population
