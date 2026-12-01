#define BASE_WAIT_TIME 10000      // Base time for first level - 3s (more generous for elderly)
#define TIME_PER_STEP 5000       // Additional time per sequence step - 1.5s

byte sequence[100];              // Storage for the light sequence
byte curLen = 0;                 // Current length of the sequence
byte inputCount = 0;             // The number of times that the player has pressed a (correct) button in a given turn 
byte lastInput = 0;              // Last input from the player
byte expRd = 0;                  // The LED that's suppose to be lit by the player
bool btnDwn = false;             // Used to check if a button is pressed
bool wait = false;               // Is the program waiting for the user to press a button
bool resetFlag = false;          // Used to indicate to the program that once the player lost
bool gameStarted = false;        // Track if game has been started by user
bool secondChance = false;       // Track if player is on their second chance
bool usedSecondChance = false;   // Track if second chance was used this round

byte soundPin = 5;               // Speaker output

byte noPins = 4;                 // Number of buttons/LEDs
byte pins[] = {2, 13, 10, 8};    // Button input pins and LED output pins
byte startPin = 2;               // First pin - press this to start
                              
long inputTime = 0;              // Timer variable for the delay between user inputs
long buttonPressTime = 0;        // Time when button was pressed (for reaction time tracking)
long sequenceStartTime = 0;      // Time when sequence playback started
long gameStartTime = 0;          // Time when current game started
long flashTime = 0;              // Timer for flashing LED
bool flashState = false;         // Current state of flashing LED

void setup() {
  delay(3000);
  Serial.begin(9600);
  
  // Set all pins as outputs initially for LED control
  for(byte i = 0; i < noPins; i++) {
    pinMode(pins[i], OUTPUT);
    digitalWrite(pins[i], LOW);
  }
  
  Serial.println("READY_TO_START");
  Serial.println("Press button 1 (pin 2) to start!");
  gameStarted = false;
  flashTime = millis();
}

///
/// Calculate allowed time based on current sequence length
/// Formula: Base time + (time per step * sequence length)
///
long getPlayerWaitTime() {
  return BASE_WAIT_TIME + (TIME_PER_STEP * curLen);
}

///
/// Sets all the pins as either INPUT or OUTPUT based on the value of 'dir'
///
void setPinDirection(byte dir) {
  for(byte i = 0; i < noPins; i++) {
    pinMode(pins[i], dir); 
  }
}

//send the same value to all the LED pins
void writeAllPins(byte val) {
  for(byte i = 0; i < noPins; i++) {
    digitalWrite(pins[i], val); 
  }
}

//Makes a (very annoying :) beep sound
void beep(byte freq) {
  analogWrite(soundPin, 200);
  delay(freq);
  analogWrite(soundPin, 0);
  delay(freq);
}

///
/// Flashes all the LEDs together
/// freq is the blink speed - small number -> fast | big number -> slow
///
void flash(short freq) {
  setPinDirection(OUTPUT);  /// We're activating the LEDS now
  for(int i = 0; i < 5; i++) {
    writeAllPins(HIGH);
    beep(50);
    delay(freq);
    writeAllPins(LOW);
    delay(freq);
  }
}

///
/// Flash the start pin while waiting for user to start
/// Returns true if button was pressed
///
bool waitForButtonPress() {
  // Set start pin as OUTPUT for LED flashing
  pinMode(startPin, OUTPUT);
  
  // Flash the start pin every 500ms
  if(millis() - flashTime >= 500) {
    flashState = !flashState;
    digitalWrite(startPin, flashState ? HIGH : LOW);
    flashTime = millis();
  }
  
  // Now check if button is pressed (switch to INPUT briefly)
  pinMode(startPin, INPUT);
  bool buttonPressed = digitalRead(startPin) == HIGH;
  
  // Switch back to OUTPUT for next flash cycle
  pinMode(startPin, OUTPUT);
  digitalWrite(startPin, flashState ? HIGH : LOW);
  
  if(buttonPressed) {
    // Button pressed! Turn off LED and give feedback
    digitalWrite(startPin, LOW);
    beep(50);
    delay(200);
    return true;  // Button was pressed
  }
  
  return false;  // Still waiting
}

///
/// This function resets all the game variables to their default values
///
void Reset() {
  flash(500);
  curLen = 0;
  inputCount = 0;
  lastInput = 0;
  expRd = 0;
  btnDwn = false;
  wait = false;
  resetFlag = false;
  secondChance = false;
  usedSecondChance = false;
  gameStartTime = millis();  // Track when game starts
  Serial.println("GAME_START");
}

///
/// User lost
///
void Lose() {
  flash(50);  
}

///
/// The arduino shows the user what must be memorized
/// Also called after losing to show you what you last sequence was
///
void playSequence() {
  sequenceStartTime = millis();  // Track when sequence starts
  
  //Loop through the stored sequence and light the appropriate LEDs in turn
  for(int i = 0; i < curLen; i++) {
    Serial.print("Seq: ");
    Serial.print(i);
    Serial.print(" Pin: ");
    Serial.println(sequence[i]);
    
    setPinDirection(OUTPUT);
    digitalWrite(sequence[i], HIGH);
    delay(500);
    digitalWrite(sequence[i], LOW);
    delay(250);
  } 
  
  long sequenceEndTime = millis();
  long sequenceDuration = sequenceEndTime - sequenceStartTime;
  Serial.print("SEQUENCE_TIME,");
  Serial.println(sequenceDuration);
}

///
/// Log the score to Serial in CSV format with additional metrics
///
void logScore(byte level) {
  long gameEndTime = millis();
  long totalGameTime = (gameEndTime - gameStartTime) / 1000;  // Convert to seconds
  
  Serial.print("SCORE,");
  Serial.print(level);
  Serial.print(",");
  Serial.print(totalGameTime);
  Serial.println();
  
  Serial.print("GAME_END,");
  Serial.print("Duration:");
  Serial.print(totalGameTime);
  Serial.println("s");
}

///
/// The events that occur upon a loss
///
void DoLoseProcess() {
  byte finalScore = curLen - 1;  // The level they reached (curLen - 1 because they failed at curLen)
  
  logScore(finalScore);          // Log score with timing info
  
  Lose();                        // Flash all the LEDS quickly (see Lose function)
  delay(1000);
  playSequence();                // Shows the user the last sequence
  delay(1000);
  
  // Reset game state and wait for new start
  gameStarted = false;
  flashTime = millis();
  Serial.println("READY_TO_START");
  Serial.println("Press button 1 (pin 2) to play again!");
}

///
/// Handle second chance - replay sequence and let user try again
///
void GiveSecondChance() {
  Serial.println("SECOND_CHANCE");
  beep(100);  // Beep to indicate mistake
  delay(300);
  beep(100);  // Double beep for second chance warning
  delay(500);
  
  // Reset the input for this round
  inputCount = 0;
  btnDwn = false;
  resetFlag = false;
  
  // Replay the sequence
  playSequence();
  beep(50);  // Ready beep
  
  // Reset timer for second attempt
  inputTime = millis();
  secondChance = true;
  usedSecondChance = true;
  
  Serial.println("Second chance - try again!");
}

///
/// Where the magic happens
///
void loop() {  
  // If game hasn't started yet, wait for start button press
  if(!gameStarted) {
    if(waitForButtonPress()) {
      Serial.println("GAME_STARTING");
      gameStarted = true;
      Reset();
    }
    return;  // Don't run the rest of the game logic
  }
  
  // Game is active - play normally
  if(!wait) {      
                            //****************//
                            // Arduino's turn //
                            //****************//
    setPinDirection(OUTPUT);                      // We're using the LEDs
    
    randomSeed(analogRead(A0));                   // https://www.arduino.cc/en/Reference/RandomSeed
    sequence[curLen] = pins[random(0,noPins)];    // Put a new random value in the next position in the sequence
    curLen++;                                     // Set the new Current length of the sequence
    
    playSequence();                               // Show the sequence to the player
    beep(50);                                     // Make a beep for the player to be aware
    
    Serial.print("Level: ");
    Serial.print(curLen);
    Serial.print(" - Allowed time: ");
    Serial.print(getPlayerWaitTime());
    Serial.println("ms");
    
    wait = true;                                  // Set Wait to true as it's now going to be the turn of the player
    inputTime = millis();                         // Store the time to measure the player's response time
    usedSecondChance = false;                     // Reset second chance flag for new level
    secondChance = false;
  } else { 
                            //***************//
                            // Player's turn //
                            //***************//
                            // Before line 286, add:
setPinDirection(OUTPUT);
writeAllPins(LOW);
delay(5);
setPinDirection(INPUT);
delay(10);
    setPinDirection(INPUT);                       // We're using the buttons
    delay(10);

    if(millis() - inputTime > getPlayerWaitTime()) {  // Check with dynamic wait time
      Serial.println("TIMEOUT");
      
      // Check if they can get a second chance
      if(!usedSecondChance) {
        GiveSecondChance();
      } else {
        // Already used second chance, game over
        beep(100);  // Beep on second failure
        delay(200);
        beep(100);
        DoLoseProcess();
      }
      return;
    }      
        
    if(!btnDwn) {
      expRd = sequence[inputCount];               // Find the value we expect from the player
      Serial.print("Expected: ");
      Serial.println(expRd);
      
      for(int i = 0; i < noPins; i++) {           // Loop through the all the pins
        if(pins[i]==expRd)                        
          continue;                               // Ignore the correct pin
        if(digitalRead(pins[i]) == HIGH) {        // Is the button pressed
          lastInput = pins[i];
          resetFlag = true;                       // Set the resetFlag - this means you lost
          btnDwn = true;                          // This will prevent the program from doing the same thing over and over again
          buttonPressTime = millis();
          
          long reactionTime = buttonPressTime - inputTime;
          Serial.print("Read: ");
          Serial.print(lastInput);
          Serial.print(" (WRONG) - Reaction: ");
          Serial.print(reactionTime);
          Serial.println("ms");
        }
      }      
    }

    if(digitalRead(expRd) == 1 && !btnDwn) {     // The player pressed the right button
      buttonPressTime = millis();
      long reactionTime = buttonPressTime - inputTime;
      
      inputTime = millis();                      // Reset timer after correct input
      lastInput = expRd;
      inputCount++;                              // The user pressed a (correct) button again
      btnDwn = true;                             // This will prevent the program from doing the same thing over and over again
      
      Serial.print("Read: ");
      Serial.print(lastInput);
      Serial.print(" (CORRECT) - Reaction: ");
      Serial.print(reactionTime);
      Serial.println("ms");
      
      // Log reaction time for analysis
      Serial.print("REACTION_TIME,");
      Serial.print(inputCount);
      Serial.print(",");
      Serial.println(reactionTime);
      
    } else {
      if(btnDwn && digitalRead(lastInput) == LOW) {  // Check if the player released the button
        btnDwn = false;
        delay(20);
        if(resetFlag) {                          // If this was set to true up above, you lost
          Serial.println("WRONG_BUTTON");
          
          // Check if they can get a second chance
          if(!usedSecondChance) {
            GiveSecondChance();
          } else {
            // Already used second chance, game over
            beep(100);  // Beep on second failure
            delay(200);
            beep(100);
            DoLoseProcess();
          }
        }
        else {
          if(inputCount == curLen) {             // Has the player finished repeating the sequence
            Serial.print("LEVEL_COMPLETE,");
            Serial.println(curLen);
            wait = false;                        // Continue to next level automatically
            inputCount = 0;                      // Reset the number of times that the player has pressed a button
            secondChance = false;                // Reset second chance for next level
            delay(1500);                         // Short delay before next level
          }
        }
      }
    }    
  }
}
