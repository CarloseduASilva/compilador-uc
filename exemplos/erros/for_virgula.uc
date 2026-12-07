// Erro sintático: as partes do for são separadas por ';', não por ','.
{
  int i;
  for (i = 0, i < 3; i += 1)
    print(i);
}
