

from flask import Flask, jsonify
from sqlalchemy import create_engine, text
import pymysql

app = Flask(__name__)

DATABASE_URL = 'mysql+pymysql://root:Lobissamarina20@localhost/chatbot'

def get_db_connection():
    """Établit une connexion à la base de données."""
    try:
        engine = create_engine(DATABASE_URL)
        return engine.connect()
    except Exception as e:
        app.logger.error(f"Erreur de connexion à la base de données : {str(e)}")
        raise

@app.route('/api/ia/structured_data', methods=['GET'])
def get_structured_data():
    try:
        with get_db_connection() as conn:

            def fetch_query(sql):
                result = conn.execute(text(sql))
                return [dict(row) for row in result.mappings()]

            # 1. Données sociodémographiques
            sociodemographique = fetch_query("""
                SELECT id_eleve, id_commune, nom_commune, nom_ceb, id_village, nom_village,
                       code_ecole, type_ecole, milieu_implantation, sexe_eleve, residence_eleve, 
                       frequentation_prescolaire, fratrie_meme_ecole, classe_redoublee, 
                       distance_eleve_ecole, type_handicap
                FROM datakix
            """)

            # 2. Environnement familial
            environnement_familial = fetch_query("""
                SELECT id_eleve, table_etude_maison, livres_maison, tableau_maison, 
                       tablette_educative, autres_materiels, menage_television, menage_radio, 
                       menage_internet, possede_telephone, parents_vivants,
                       profession_pere, profession_mere, instruction_pere, instruction_mere,
                       statut_matrimonial_pere, statut_matrimonial_mere, tuteur_eleve
                FROM datakix
            """)

            # 3. Assiduité (retards et absences par mois)
            assiduite = fetch_query("""
                SELECT id_eleve, 
                       retards_septembre, retards_octobre, retards_novembre, retards_decembre,
                       retards_janvier, retards_fevrier, retards_mars, retards_avril, 
                       retards_mai, retards_juin, retards_juillet,
                       absences_septembre, absences_octobre, absences_novembre, absences_decembre,
                       absences_janvier, absences_fevrier, absences_mars, absences_avril, 
                       absences_mai, absences_juin, absences_juillet
                FROM datakix
            """)

            # 4. Performances scolaires (T1 et T2)
            performances = fetch_query("""
                SELECT id_eleve,
                       note_expression_orale_t1, note_lecture_t1, note_ecriture_t1,
                       note_copie_t1, note_dictee_t1, note_calcul_t1, note_dessin_t1, 
                       note_recitation_t1, note_sensoriel_t1, total_pondere_t1, 
                       moyenne_t1, rang_t1, appreciation_t1,
                       note_expression_orale_t2, note_lecture_t2, note_ecriture_t2,
                       note_copie_t2, note_dictee_t2, note_calcul_t2, note_dessin_t2, 
                       note_recitation_t2, note_sensoriel_t2, total_pondere_t2, 
                       moyenne_t2, rang_t2, appreciation_t2
                FROM datakix
            """)

            # 5. Bien-être
            bien_etre = fetch_query("""
                SELECT id_eleve, victime_stigmatisation, victime_violence_physique, 
                       victime_violence_sexuelle, victime_violence_emotionnelle, aucune_violence
                FROM datakix
            """)

            # 6. Caractéristiques de l'école
            caracteristiques_ecole = fetch_query("""
                SELECT id_eleve, code_ecole, classe_frequentee, annee_scolaire, internet, 
                       espace_sportif, electricite, programme_ecole, point_eau,
                       nb_classe_electrifiees, nombre_classe, type_ecole, milieu_implantation,
                       matricule_directeur, pas_activites_parascolaires, club_eveil
                FROM datakix
            """)

            # 7. Ressources pédagogiques
            ressources_pedagogiques = fetch_query("""
                SELECT id_eleve, manuels_lecture_cp1, manuels_expression_cp1, manuels_math_cp1,
                       manuels_sensoriel_cp1, manuels_lecture_cp2, manuels_expression_cp2, 
                       manuels_math_cp2, manuels_sensoriel_cp2
                FROM datakix
            """)

            return jsonify({
                "sociodemographique": sociodemographique,
                "environnement_familial": environnement_familial,
                "assiduite": assiduite,
                "performances": performances,
                "bien_etre": bien_etre,
                "caracteristiques_ecole": caracteristiques_ecole,
                "ressources_pedagogiques": ressources_pedagogiques,
            }), 200

    except Exception as e:
        app.logger.error(f"Erreur dans get_structured_data : {str(e)}")
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True)
   