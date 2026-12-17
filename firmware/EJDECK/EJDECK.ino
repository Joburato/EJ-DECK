// EJ//DECK firmware v2 - Arduino Nano
// O firmware so le o hardware e repassa ao PC. Modo, shift, calibracao e LEDs
// sao decididos pelo app do PC. Protocolo completo no README.
//
// Um sketch, dois modelos. Escolha na compilacao:
//   arduino-cli compile -b arduino:avr:nano --build-property "compiler.cpp.extra_flags=-DMODELO=2" firmware/EJDECK

#ifndef MODELO
#define MODELO 2  // EJDeck
#endif

#define VERSAO 2

// Ordem dos botoes: macros primeiro, depois MODE e SHIFT (sempre os 2 ultimos).
// Ordem dos LEDs: bit 0 da camada, bit 1 da camada, shift (o app cicla 4 camadas pelo MODE).
#if MODELO == 1
// LauraDeck: 6 pots, 6 macros
#define NOME_MODELO "6P6B"
const byte POTS[] = {A0, A1, A2, A3, A4, A5};
const bool INVERTE_POT[] = {false, false, false, false, false, false};
const byte BTNS[] = {2, 3, 4, 5, 6, 7, 8, 9};  // D8 = MODE, D9 = SHIFT
const byte LEDS[] = {10, 11, 12};
#elif MODELO == 2
// EJDeck: 4 pots, 9 macros. Pinos como soldados (teste de solda), nao o diagrama.
#define NOME_MODELO "4P9B"
const byte POTS[] = {A0, A1, A3, A5};  // pots 3 e 4 ressoldados em A3 e A5
const bool INVERTE_POT[] = {true, true, true, true};  // diminuiam girando para a direita
const byte BTNS[] = {11, 10, 8, 7, 9, 4, 6, 12, 5, 2, 3};  // D2 = MODE, D3 = SHIFT
const byte LEDS[] = {A4, A2, 13};  // LEDs ainda nao soldados. A2 a confirmar: o diagrama punha o LED 2 em A5, que virou pot
#else
#error "MODELO invalido"
#endif

const byte N_POTS = sizeof(POTS);
const byte N_BTNS = sizeof(BTNS);
const byte N_LEDS = sizeof(LEDS);

const int LIMIAR_POT = 8;           // ignora ruido pequeno do pot
const unsigned long DEBOUNCE = 25;  // ms

int pot[N_POTS];
bool btn[N_BTNS];
unsigned long tempoBtn[N_BTNS];

char cmd[24];
byte cmdLen = 0;

int lerPot(byte i) {
  long soma = 0;
  for (byte n = 0; n < 5; n++) {
    soma += analogRead(POTS[i]);
    delayMicroseconds(200);
  }
  int v = soma / 5;
  return INVERTE_POT[i] ? 1023 - v : v;
}

void enviarId() {
  Serial.print(F("ID:EJDECK;V:"));
  Serial.print(VERSAO);
  Serial.print(F(";MODELO:"));
  Serial.print(F(NOME_MODELO));
  Serial.print(F(";P:"));
  Serial.print(N_POTS);
  Serial.print(F(";B:"));
  Serial.print(N_BTNS);
  Serial.print(F(";L:"));
  Serial.println(N_LEDS);
}

void enviarEstado() {
  Serial.print(F("P:"));
  for (byte i = 0; i < N_POTS; i++) {
    if (i) Serial.print(',');
    Serial.print(pot[i]);
  }
  Serial.print(F(";B:"));
  for (byte i = 0; i < N_BTNS; i++) {
    if (i) Serial.print(',');
    Serial.print(btn[i]);
  }
  Serial.println();
}

// Comandos do PC, um por linha:
//   ?        -> responde ID e estado atual
//   L:1,0,1  -> liga/desliga os LEDs (bit 0, bit 1, shift)
void executar(const char* c) {
  if (c[0] == '?' && c[1] == 0) {
    enviarId();
    enviarEstado();
  } else if (c[0] == 'L' && c[1] == ':') {
    const char* p = c + 2;
    for (byte i = 0; i < N_LEDS && *p; i++) {
      digitalWrite(LEDS[i], *p == '1' ? HIGH : LOW);
      while (*p && *p != ',') p++;
      if (*p == ',') p++;
    }
  } else {
    Serial.print(F("ERR:"));
    Serial.println(c);
  }
}

void lerSerial() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\r') continue;
    if (ch == '\n') {
      cmd[cmdLen] = 0;
      if (cmdLen) executar(cmd);
      cmdLen = 0;
    } else if (cmdLen < sizeof(cmd) - 1) {
      cmd[cmdLen++] = ch;
    }  // linha longa demais: o resto e descartado e vira ERR
  }
}

void setup() {
  Serial.begin(115200);

  for (byte i = 0; i < N_LEDS; i++) pinMode(LEDS[i], OUTPUT);
  for (byte i = 0; i < N_BTNS; i++) {
    pinMode(BTNS[i], INPUT_PULLUP);  // botao entre pino e GND, sem resistor
    btn[i] = digitalRead(BTNS[i]) == LOW;
  }
  for (byte i = 0; i < N_POTS; i++) pot[i] = lerPot(i);

  // Acende cada LED em ordem ao ligar: mostra que a placa esta viva e confirma a ordem.
  for (byte i = 0; i < N_LEDS; i++) {
    digitalWrite(LEDS[i], HIGH);
    delay(150);
    digitalWrite(LEDS[i], LOW);
  }

  enviarId();
  enviarEstado();
}

void loop() {
  bool mudou = false;

  for (byte i = 0; i < N_BTNS; i++) {
    bool apertado = digitalRead(BTNS[i]) == LOW;
    if (apertado != btn[i] && millis() - tempoBtn[i] > DEBOUNCE) {
      btn[i] = apertado;
      tempoBtn[i] = millis();
      mudou = true;
    }
  }

  for (byte i = 0; i < N_POTS; i++) {
    int v = lerPot(i);
    if (abs(v - pot[i]) > LIMIAR_POT) {
      pot[i] = v;
      mudou = true;
    }
  }

  if (mudou) enviarEstado();
  lerSerial();
}
