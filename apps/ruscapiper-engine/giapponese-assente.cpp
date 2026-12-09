// ---------------------------------------------------------------------------
// RuscaLinux — ruscapiper-engine: Piper senza le voci giapponesi.
// GPL-3.0-or-later.
//
// Da Piper 1.9.0 libpiper legge anche le voci giapponesi, con il fonetizzatore
// di libpiper/src/japanese_phonemizer.cpp, che usa OpenJTalk. La build di
// Piper scaricherebbe OpenJTalk da GitHub durante la compilazione, e le voci
// giapponesi vogliono anche un dizionario di circa 107 MB, che Piper si
// aspetta di scaricare quando serve. Le regole di RuscaLinux non lo
// permettono (compilazione senza rete, motori senza rete), e RuscaLLisse non
// ha voci giapponesi.
//
// Questo file prende il posto di japanese_phonemizer.cpp: definisce la stessa
// classe, con la dichiarazione di Piper (japanese_phonemizer.h), ma load()
// risponde sempre di no. Piper allora rifiuta di aprire una voce giapponese
// (piper_create() restituisce NULL), come quando manca il dizionario; tutte
// le altre voci non passano mai di qui. Il codice di Piper resta invariato.
//
// Se una release nuova di Piper cambia la dichiarazione della classe, la
// compilazione si ferma qui: il file va aggiornato insieme alla release.
// ---------------------------------------------------------------------------
#include "japanese_phonemizer.h"

#include <cstdio>

namespace piper {

JapanesePhonemizer::JapanesePhonemizer() = default;

JapanesePhonemizer::~JapanesePhonemizer() = default;

bool JapanesePhonemizer::load(const std::string & /*openjtalk_dict_dir*/) {
  std::fprintf(stderr,
               "ruscapiper-engine: le voci giapponesi non sono incluse "
               "(Piper e' compilato senza OpenJTalk)\n");
  return false;
}

std::vector<std::string> JapanesePhonemizer::phonemize(const std::string &) {
  return {};
}

std::vector<std::string>
JapanesePhonemizer::splitSentences(const std::string &text) {
  return {text};
}

std::string JapanesePhonemizer::phonemizeSentence(const std::string &) {
  return {};
}

} // namespace piper
