<?php

// Runs before OSPOS in every PHP process the TextTest rig starts. CodeIgniter's .env loader keeps
// values that are already in $_ENV, so settings placed here take precedence over .env. Passing them
// as one JSON variable keeps names such as database.default.port, which PHP on Windows drops from
// the environment because of the dots.

$settings = json_decode(getenv('TEXTTEST_OSPOS_SETTINGS') ?: '{}', true, flags: JSON_THROW_ON_ERROR);

foreach ($settings as $name => $value) {
    $_ENV[$name] = $value;
    $_SERVER[$name] = $value;
}
