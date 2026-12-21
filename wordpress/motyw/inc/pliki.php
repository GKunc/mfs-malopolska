<?php
/**
 * Typ i rozmiar pliku przy linkach do dokumentów w treści, np. „PDF · 276 kB”.
 *
 * Rozmiar bierze z pliku w Bibliotece mediów (wp-content/uploads). Dla dokumentów, które wciąż leżą
 * na starej stronie, używa rozmiarów zapisanych w assets/pliki.json; nieznany rozmiar pomija.
 */

defined( 'ABSPATH' ) || exit;

const MFS_ROZSZERZENIA = 'pdf|docx?|xlsx?|rtf|odt|ods|zip|pptx?';

add_filter( 'the_content', 'mfs_oznacz_pliki', 20 );
function mfs_oznacz_pliki( $tresc ) {
	if ( false === stripos( $tresc, '<a' ) ) {
		return $tresc;
	}
	return preg_replace_callback( '#<a\b([^>]*)>(.*?)</a>#is', 'mfs_oznacz_link_do_pliku', $tresc );
}

function mfs_oznacz_link_do_pliku( $dopasowanie ) {
	list( $calosc, $atrybuty, $tekst ) = $dopasowanie;
	if ( false !== strpos( $tekst, 'class="filetype"' ) || ! preg_match( '#\shref=(["\'])(.*?)\1#i', $atrybuty, $href ) ) {
		return $calosc;
	}
	$url     = html_entity_decode( $href[2], ENT_QUOTES );
	$sciezka = (string) wp_parse_url( $url, PHP_URL_PATH );
	if ( ! preg_match( '#\.(' . MFS_ROZSZERZENIA . ')$#i', $sciezka, $rozszerzenie ) ) {
		return $calosc;
	}
	$etykieta = strtoupper( $rozszerzenie[1] );
	$rozmiar  = mfs_rozmiar_pliku( $url );
	if ( $rozmiar ) {
		$etykieta .= ' · ' . mfs_formatuj_rozmiar( $rozmiar );
	}
	return '<a' . $atrybuty . '>' . $tekst . ' <span class="filetype">' . esc_html( $etykieta ) . '</span></a>';
}

function mfs_rozmiar_pliku( $url ) {
	static $znane = null;
	$katalog   = wp_get_upload_dir();
	$bez_http  = static function ( $adres ) {
		return preg_replace( '#^https?:#i', '', $adres );
	};
	$baza      = $bez_http( $katalog['baseurl'] ) . '/';
	$adres     = $bez_http( $url );
	if ( 0 === strpos( $adres, $baza ) ) {
		$wzgledna = rawurldecode( substr( $adres, strlen( $baza ) ) );
		if ( false === strpos( $wzgledna, '..' ) ) {
			$plik = $katalog['basedir'] . '/' . $wzgledna;
			if ( is_file( $plik ) ) {
				return (int) filesize( $plik );
			}
		}
	}
	if ( null === $znane ) {
		$json  = get_theme_file_path( 'assets/pliki.json' );
		$znane = is_readable( $json ) ? (array) json_decode( (string) file_get_contents( $json ), true ) : array();
	}
	return isset( $znane[ $url ] ) ? (int) $znane[ $url ] : 0;
}

function mfs_formatuj_rozmiar( $bajty ) {
	if ( $bajty < 1024 * 1024 ) {
		return max( 1, (int) round( $bajty / 1024 ) ) . ' kB';
	}
	return number_format( $bajty / 1024 / 1024, 1, ',', '' ) . ' MB';
}
